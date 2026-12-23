#!/usr/bin/env python3
"""The slow test scripts' CPU and wall seconds, from runs' logs, for tools/ci_shards.js's COST: the median of the logs
given. Give those of three pushes or more, both workflows': one runner in three is a third quicker than the rest.

    gh run view <run-id> --repo <owner>/<repo> --log > /tmp/run.log
    python3 tools/ci_costs.py /tmp/run.log                            # dearest first
    python3 tools/ci_costs.py /tmp/run*.log --write tools/ci_shards.js # replace the table

tools/run_scripts.py heads each script's log group with its seconds and CPU
seconds. Each workflow runs its own scripts, so --write keeps a row the logs do
not hold while its file is there.
"""
import argparse
import collections
import re
import statistics
import sys
from pathlib import Path

GROUP = re.compile(r"##\[group\](tests/\S+(?: \d+/\d+)?) \((\d+)s, exit \d+, cpu ([\d.]+)s")
ROW = re.compile(r'^  "(tests/[^"]+)": \[([\d.]+), (\d+)\],$', re.M)
MIN_CPU, MIN_SECONDS = 2, 10  # a row: this much of a core, or this long on the clock; the rest is DEFAULT_COST's
#: Or this long on the clock with hardly a core in use: it waits on clocks of its own, and with no row it starts among a
#: shard's last, which then stands idle for it (sw_shell_recovery: 8 s, 0.3 of a core).
WAITS_SECONDS, WAITS_CPU = 5, 0.2
ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", nargs="+")
    ap.add_argument("--write", metavar="CI_SHARDS_JS", help="rewrite that file's COST table from these runs")
    args = ap.parse_args()
    seen = collections.defaultdict(list)
    for log in args.log:
        for name, s, cpu in GROUP.findall(Path(log).read_text(errors="replace")):
            seen[name].append((float(cpu), int(s)))
    if not seen:
        sys.exit(f"ci_costs: no script groups in {' '.join(args.log)}: pass `gh run view <id> --log` output")
    costs = {name: (round(statistics.median(c for c, _ in v), 1), round(statistics.median(s for _, s in v)))
             for name, v in seen.items()}
    text = Path(args.write).read_text(encoding="utf-8") if args.write else ""
    if args.write:
        start = text.index("const COST = {\n") + len("const COST = {\n")
        end = text.index("};", start)
        held = {n: (float(c), int(s)) for n, c, s in ROW.findall(text[start:end]) if (ROOT / n.split(" ")[0]).exists()}
        costs = {**held, **costs}
    rows = [f'  "{n}": [{c:g}, {s}],\n' for n, (c, s) in sorted(costs.items(), key=lambda kv: (-kv[1][0], kv[0]))
            if c >= MIN_CPU or s >= MIN_SECONDS or (s >= WAITS_SECONDS and c < s * WAITS_CPU)]
    if args.write:
        Path(args.write).write_text(text[:start] + "".join(rows) + text[end:], encoding="utf-8")
        print(f"ci_costs: {len(rows)} rows written to {args.write}")
    else:
        print("".join(rows), end="")


if __name__ == "__main__":
    main()
