#!/usr/bin/env python3
"""The slow test scripts' seconds, from runs' logs, for tools/ci_shards.js's COST: the median of the logs given. Give
those of three pushes or more, both workflows': one runner in three is a third quicker than the rest.

    gh run view <run-id> --repo <owner>/<repo> --log > /tmp/run.log
    python3 tools/ci_costs.py /tmp/run.log                            # slowest first
    python3 tools/ci_costs.py /tmp/run*.log --write tools/ci_shards.js # replace the table

tools/run_scripts.py heads each script's log group with its seconds. The fast
tier's scripts come from its own run (fast-tests.yml), so --write keeps a row the
log does not hold while its file is there.
"""
import argparse
import collections
import re
import statistics
import sys
from pathlib import Path

GROUP = re.compile(r"##\[group\](tests/\S+(?: \d+/\d+)?) \((\d+)s, exit")
ROW = re.compile(r'^  "(tests/[^"]+)": (\d+),$', re.M)
MIN_SECONDS = 4  # quicker ones are DEFAULT_COST's business; at 20 a shard's 5-19 s scripts, ~400 s in all, went uncounted
ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", nargs="+")
    ap.add_argument("--write", metavar="CI_SHARDS_JS", help="rewrite that file's COST table from this run")
    args = ap.parse_args()
    seen = collections.defaultdict(list)
    for log in args.log:
        for name, s in GROUP.findall(Path(log).read_text(errors="replace")):
            seen[name].append(int(s))
    secs = {name: round(statistics.median(v)) for name, v in seen.items()}
    if not secs:
        sys.exit(f"ci_costs: no script groups in {' '.join(args.log)}: pass `gh run view <id> --log` output")
    if args.write:
        path = Path(args.write)
        text = path.read_text(encoding="utf-8")
        start = text.index("const COST = {\n") + len("const COST = {\n")
        end = text.index("};", start)
        held = {n: int(s) for n, s in ROW.findall(text[start:end]) if (ROOT / n.split(" ")[0]).exists()}
        secs = {**held, **secs}
    rows = [f'  "{n}": {s},\n' for n, s in sorted(secs.items(), key=lambda kv: (-kv[1], kv[0])) if s >= MIN_SECONDS]
    if args.write:
        path.write_text(text[:start] + "".join(rows) + text[end:], encoding="utf-8")
        print(f"ci_costs: {len(rows)} rows written to {path}")
    else:
        print("".join(rows), end="")


if __name__ == "__main__":
    main()
