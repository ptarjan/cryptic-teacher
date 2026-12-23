#!/usr/bin/env python3
"""The slow test scripts' seconds, from runs' logs, for tools/ci_shards.js's COST and FAST_COST: the median of the logs
given. Give those of three pushes or more, both workflows': one runner in three is a third quicker than the rest.

    gh run view <run-id> --repo <owner>/<repo> --log > /tmp/run.log
    python3 tools/ci_costs.py /tmp/run.log                            # slowest first
    python3 tools/ci_costs.py /tmp/run*.log --write tools/ci_shards.js # replace the table

tools/run_scripts.py heads each script's log group with its seconds and CPU
seconds. The corpus tiers are dealt by the first (COST), the fast tier by both
(FAST_COST: a script of tests/fast_tier.txt). Each tier's scripts come from its
own workflow's run, so --write keeps a row the logs do not hold while its file
is there.
"""
import argparse
import collections
import re
import statistics
import sys
from pathlib import Path

GROUP = re.compile(r"##\[group\](tests/\S+(?: \d+/\d+)?) \((\d+)s, exit \d+(?:, cpu ([\d.]+)s)?")
ROW = re.compile(r'^  "(tests/[^"]+)": (\d+),$', re.M)
FAST_ROW = re.compile(r'^  "(tests/[^"]+)": \[([\d.]+), (\d+)\],$', re.M)
MIN_SECONDS = 4  # quicker ones are DEFAULT_COST's business; at 20 a shard's 5-19 s scripts, ~400 s in all, went uncounted
MIN_CPU, MIN_FAST_SECONDS = 2, 10  # a FAST_COST row: this much of a core, or this long on the clock
ROOT = Path(__file__).resolve().parent.parent


def order(item):
    """A table's rows, dearest first."""
    name, v = item
    return -(v[0] if isinstance(v, list) else v), name


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", nargs="+")
    ap.add_argument("--write", metavar="CI_SHARDS_JS", help="rewrite that file's COST table from this run")
    args = ap.parse_args()
    seen, cpu = collections.defaultdict(list), collections.defaultdict(list)
    for log in args.log:
        for name, s, c in GROUP.findall(Path(log).read_text(errors="replace")):
            seen[name].append(int(s))
            if c:
                cpu[name].append(float(c))
    secs = {name: round(statistics.median(v)) for name, v in seen.items()}
    if not secs:
        sys.exit(f"ci_costs: no script groups in {' '.join(args.log)}: pass `gh run view <id> --log` output")
    listed = {x.strip() for x in (ROOT / "tests" / "fast_tier.txt").read_text(encoding="utf-8").splitlines()}
    fast = {n: [round(statistics.median(v), 1), secs[n]] for n, v in cpu.items() if n.split(" ")[0] in listed}
    text = Path(args.write).read_text(encoding="utf-8") if args.write else ""
    # Each table: its rows as written, the logs' values, which are worth a row, and how one is shown.
    for name, row, value, now, keep, show in (
            ("COST", ROW, lambda m: int(m[1]), secs, lambda s: s >= MIN_SECONDS, str),
            ("FAST_COST", FAST_ROW, lambda m: [float(m[1]), int(m[2])], fast,
             lambda v: v[0] >= MIN_CPU or v[1] >= MIN_FAST_SECONDS, lambda v: f"[{v[0]:g}, {v[1]}]")):
        if args.write:
            start = text.index(f"const {name} = {{\n") + len(f"const {name} = {{\n")
            end = text.index("};", start)
            held = {m[0]: value(m) for m in row.findall(text[start:end]) if (ROOT / m[0].split(" ")[0]).exists()}
            now = {**held, **now}
        rows = "".join(f'  "{n}": {show(v)},\n' for n, v in sorted(now.items(), key=order) if keep(v))
        if args.write:
            text = text[:start] + rows + text[end:]
            print(f"ci_costs: {name}: {rows.count(chr(10))} rows")
        else:
            print(f"const {name} = {{\n{rows}}};")
    if args.write:
        Path(args.write).write_text(text, encoding="utf-8")

if __name__ == "__main__":
    main()
