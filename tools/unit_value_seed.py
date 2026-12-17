#!/usr/bin/env python3
"""Seed unit_value.json from what the queue logged, so value_held acts from its first pass.

    HOME=/data/home /data/home/venv-ocr/bin/python tools/unit_value_seed.py [HOURS=12] [OUT]

Reads the tail of ~/.cache/corpus_queue/full_pass.log (clock UTC-6): each finished read's reason, paper-decade, slot seconds (all its runs,
a never-read page's scan too) and "(new)" puzzles. Solution reads are left out as the queue leaves them out. Card seconds are 0 (the
price is the slot seconds until the queue measures its own). OUT defaults to unit_value.path(); an existing file is not overwritten."""
import collections
import io
import contextlib
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unit_value
import first_reads

with contextlib.redirect_stdout(io.StringIO()):
    import edition_queue as eq


def main(hours=12.0, out=None):
    out = out or unit_value.path()
    if os.path.exists(out):
        return f"{out} exists: left as it is"
    log = os.path.expanduser("~/.cache/corpus_queue/full_pass.log")
    now = time.time()
    with open(log, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 120_000_000))
        f.readline()
        lines = f.read().decode("utf8", "replace").splitlines()
    parsed = []
    for l in lines:
        m = re.match(r"(\d\d):(\d\d):(\d\d) (.*)", l)
        if m:
            parsed.append([int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]), m[4]])
    day, today = 0, int((now - 6 * 3600) // 86400)
    stamp = [0] * len(parsed)
    for i in range(len(parsed) - 1, -1, -1):
        stamp[i] = (today + day) * 86400 + parsed[i][0] + 6 * 3600
        if i and parsed[i][0] < parsed[i - 1][0] - 43200:
            day -= 1
    cur, runs, new, scan = {}, collections.defaultdict(lambda: [0.0, 0, None, 0.0]), collections.Counter(), collections.Counter()
    rows = []
    for (s, x), t in zip(parsed, stamp):
        if t < now - hours * 3600:
            continue
        if m := re.match(r"start (read|scan) (\S+) \((.*)\)$", x):
            cur[m[1], m[2]] = (t, m[3])
        elif m := re.match(r"read (\S+): .*\(new\)", x):
            new[m[1]] += 1
        elif m := re.match(r"end (read|scan) (\S+?)(?: \(batch.*?\))?: (.*?) in (\d+)s", x):
            kind, rel, what, secs = m[1], m[2], m[3], int(m[4])
            began = cur.pop((kind, rel), None)
            if began is None:
                continue
            if kind == "scan":
                scan[rel] += secs
                continue
            run = runs[rel, began[1]]
            run[0] += secs
            if not what.startswith("deferred"):
                reason = began[1]
                if (what.startswith("done") or what.startswith("failed")) and not eq.solution_reason(reason) and reason not in eq.CHECKS_MODEL:
                    slot = run[0] + (scan[rel] if reason in eq.NEW_WORK else 0)
                    rows.append([t, reason, first_reads.group_of(rel), int(new.pop(rel, 0)), slot, slot, 0.0])
                runs.pop((rel, began[1]), None)
    import json
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump(rows, f)
    return f"{len(rows)} reads of the last {hours:g} h written to {out}"


if __name__ == "__main__":
    print(main(float(sys.argv[1]) if len(sys.argv) > 1 else 12.0, sys.argv[2] if len(sys.argv) > 2 else None))
