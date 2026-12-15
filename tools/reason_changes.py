#!/usr/bin/env python3
"""Which reread reasons change nothing: the plan puts those behind the rereads that write.

12-15 (queue log, 48 h): 242 reasons of rereads took 137 job-hours; 100 of them, 17.6 job-hours and 535 reads, wrote not a file
(no new puzzle, no update of a held one: their reads ended refused or held unchanged), and 6,100 more of their reads
stood in the plan, in the order the plan gave their reasons, ahead of reasons that write. The other 46 reasons that
gave no NEW puzzle did write: they mend or complete filed puzzles (updates), which is no waste, so only a reason whose
reads wrote NOTHING at all is put behind.

A read counts here by what its process wrote (BandYield.reaped_yield: files, whole puzzles), a read that left no
tally as 0. A reason is idle when none of its reads in the last first_reads.OK_HOURS (the newest first_reads.KEEP) wrote,
and so many reads writing nothing would be improbable were it as likely to write as the rereads together (the
queue's own Poisson bound, SETTLE_P, as settle_hours uses it: a reason with a few reads is not proven idle, one with
none is not judged). Idle reasons only change places: each stays in the plan and starts when no other reread of
its rank waits, as before the first of them was measured (they age out of the window and are measured again).

Pure part: idle_reasons. The tally (Tally) is a small json file next to class_yield_new_puzzles.json, rows
[when, reason, wrote]."""
import json
import os
import threading
import time
from pathlib import Path

import first_reads


def tally_path():
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "reason_changes.json"


def idle_reasons(rows, now, improbable):
    """The set of reasons among `rows` ([when, reason, files written]) whose reads in the last first_reads.OK_HOURS (at most the
    newest first_reads.KEEP of each) wrote nothing, `improbable(mu)` saying that no write is improbable when `mu` writes were
    expected: mu is the reason's reads at the rate of reads that wrote among all the reasons' reads together."""
    live = [r for r in rows if now - r[0] <= first_reads.OK_HOURS * 3600]
    live.sort(key=lambda r: r[0], reverse=True)
    mine, seen = {}, {}
    for _when, reason, wrote in live:
        if seen.get(reason, 0) >= first_reads.KEEP:
            continue
        seen[reason] = seen.get(reason, 0) + 1
        got = mine.setdefault(reason, [0, 0])
        got[0] += 1
        got[1] += 1 if wrote else 0
    reads = sum(n for n, _ in mine.values())
    wrote = sum(w for _, w in mine.values())
    if not reads or not wrote:
        return set()  # nothing wrote anywhere: nothing tells one reason from another
    rate = wrote / reads
    return {r for r, (n, w) in mine.items() if not w and improbable(n * rate)}


class Tally:
    """The rereads' outcomes, [when, reason, files written], in a file the planner's fork reads."""

    def __init__(self, path=tally_path, clock=time.time):
        self.path, self.clock, self.lock = path, clock, threading.Lock()

    def rows(self):
        try:
            return [r for r in json.loads(Path(self.path()).read_text())
                    if isinstance(r, list) and len(r) == 3 and isinstance(r[1], str)]
        except (OSError, ValueError):
            return []

    def note(self, unit, wrote):
        """Take the end of a read of `unit` (a reread: not a first read, not the Listener's) that wrote `wrote` files."""
        if unit.get("kind") != "read" or not unit.get("reason") or first_reads.is_first_read(unit) \
                or unit.get("paper") == "listener":
            return
        with self.lock:
            now = self.clock()
            rows = [r for r in self.rows() if now - r[0] <= first_reads.OK_HOURS * 3600]
            rows.append([now, unit["reason"], int(wrote or 0)])
            kept, seen = [], {}
            for r in reversed(rows):
                if seen.get(r[1], 0) >= first_reads.KEEP:
                    continue
                seen[r[1]] = seen.get(r[1], 0) + 1
                kept.append(r)
            try:
                path = Path(self.path())
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
                tmp.write_text(json.dumps(kept[::-1]))
                os.replace(tmp, path)
            except OSError:
                pass

    def idle(self, improbable):
        try:
            return idle_reasons(self.rows(), self.clock(), improbable)
        except Exception:
            return set()
