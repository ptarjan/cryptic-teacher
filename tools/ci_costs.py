#!/usr/bin/env python3
"""Per-script seconds from a tests.yml run's log, in the shape of ci_shards.js's COST.

    gh run view <run-id> --repo <owner>/<repo> --log > /tmp/run.log
    python3 tools/ci_costs.py /tmp/run.log            # the COST entries, slowest first
    python3 tools/ci_costs.py /tmp/run.log --top 10   # a table of the slowest, for a report

A serial script's seconds are the span of its log group in "Run this shard of
the test scripts": the workflow opens a `::group::<interpreter> <item>` before
each script and closes it right after, so the span is the script alone (the
dirty-tree check that follows is ITEM_OVERHEAD in the splitter). The PARALLEL
items (smoke slices) run in the background and their logs are printed after
the serial scripts, so a group's span there is only the wait for it; they are
reported by what the shard took as a whole instead (see --shards).

A run that has red shards still gives true spans for the scripts that ran to
the end; a script that failed early is shorter than its green self, so measure
from a green run when there is one.
"""
import argparse
import re
import sys
from datetime import datetime

STEP = "Run this shard of the test scripts"
LINE = re.compile(r"﻿?(\d{4}-\d\d-\d\dT[\d:.]+)Z (.*)")
GROUP = re.compile(r"##\[group\](python3|bash|node) (.*)")
MIN_SECONDS = 5  # shorter ones are DEFAULT_COST's business


def stamp(text):
    return datetime.fromisoformat(text[:26])


def read(path):
    """({item: seconds} of the serial scripts, {job: seconds of its run step},
    the jobs that ran a serial script)."""
    open_group, scripts, steps, serial = {}, {}, {}, set()
    with open(path, errors="replace") as f:
        for raw in f:
            parts = raw.rstrip("\n").split("\t", 2)
            if len(parts) < 3 or not parts[0].startswith("tests ") or parts[1] != STEP:
                continue
            m = LINE.match(parts[2])
            if not m:
                continue
            job, (at, text) = parts[0], (stamp(m.group(1)), m.group(2))
            first, _ = steps.get(job, (at, at))
            steps[job] = (first, at)
            g = GROUP.match(text)
            if g:
                open_group[job] = (g.group(2), at)
            elif text.startswith("##[endgroup]") and job in open_group:
                item, began = open_group.pop(job)
                if "smoke_test" not in item:
                    scripts[item] = (at - began).total_seconds()
                    serial.add(job)
    return scripts, {job: (b - a).total_seconds() for job, (a, b) in steps.items()}, serial


def smoke_seconds(steps, serial):
    """One smoke slice's seconds, from the shards that ran nothing else: the
    median of their run step. None when the run had no such shard."""
    own = sorted(secs for job, secs in steps.items() if job not in serial)
    return own[len(own) // 2] if own else None


def write(path, scripts, smoke):
    """Replace the COST table in ci_shards.js with this run's measurements, so
    the splitter's one source of timings is regenerated, not edited by hand.
    Scripts under MIN_SECONDS fall back to DEFAULT_COST; the smoke slice keeps
    its entry (and the comment above it) unless the run measured it, and so does
    a script the run did not hold (the fast tier's, whose workflow splits by this
    table too) while its file is there."""
    import re
    from pathlib import Path
    text = open(path, encoding="utf-8").read()
    start = text.index("const COST = {")
    end = text.index("\n};", start)
    block = text[start:end]
    smoke_line = re.search(r'^  "tools/smoke_test\.js": (\d+),$', block, re.M)
    keep = block[: smoke_line.start()] if smoke_line else block + "\n"
    cost = round(smoke) if smoke else int(smoke_line.group(1))
    root = Path(__file__).resolve().parent.parent
    held = {item: int(secs) for item, secs in re.findall(r'^  "(tests/[^"]+)": (\d+),$', block, re.M)
            if item not in scripts and (root / item).exists()}
    scripts = {**held, **scripts}
    rows = [f'  "tools/smoke_test.js": {cost},']
    rows += [f'  "{item}": {round(secs)},' for item, secs in sorted(scripts.items(), key=lambda kv: (-kv[1], kv[0]))
             if secs >= MIN_SECONDS]
    open(path, "w", encoding="utf-8").write(text[:start] + keep + "\n".join(rows) + text[end:])
    print(f"ci_costs: {len(rows)} entries written to {path}, smoke slice {cost}s")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log")
    ap.add_argument("--top", type=int, help="print a table of the N slowest scripts instead")
    ap.add_argument("--shards", action="store_true", help="print each shard's run step seconds")
    ap.add_argument("--write", metavar="CI_SHARDS_JS", help="rewrite that file's COST table from this run")
    args = ap.parse_args()
    scripts, steps, serial = read(args.log)
    if not scripts:
        sys.exit(f"ci_costs: no script groups in {args.log}: pass `gh run view <id> --log` output")
    ranked = sorted(scripts.items(), key=lambda kv: (-kv[1], kv[0]))
    if args.write:
        write(args.write, scripts, smoke_seconds(steps, serial))
    elif args.shards:
        for job, secs in sorted(steps.items()):
            print(f"{job}: {secs:.0f}s")
    elif args.top:
        for item, secs in ranked[: args.top]:
            print(f"{secs:7.1f}s  {item}")
    else:
        for item, secs in ranked:
            if secs >= MIN_SECONDS:
                print(f'  "{item}": {round(secs)},')


if __name__ == "__main__":
    main()
