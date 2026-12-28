#!/usr/bin/env python3
"""The planner's measure of spend: the bridge's and the burn's read off transcripts, and the burn's CPU."""
import datetime as dt
import json
from pathlib import Path
import sys
import time

import _path  # puts tools/ on sys.path
from _check import report, wrong
import _planner  # reads none of the live lists, and no fixture counts as recent
import prereset_plan as pp
import transcripts

def tree_self_test():
    """The burn's CPU is every process under the topmost prereset_backfill.sh,
    and only those; busy ticks leave out idle and iowait."""
    sh = b"/bin/bash\0tools/prereset_backfill.sh\0"
    table = {1: (0, b"init", 1000), 10: (1, b"plugin-run.py", 5),
             11: (10, sh, 100), 12: (11, sh, 20),            # a subshell of it
             13: (12, b"claude\0-p\0", 300), 14: (13, b"node", 7),
             20: (1, b"claude\0--output-format\0", 900)}   # the bridge
    if wrong(pp.burn_ticks(table) != 427):
        print(f"FAIL burn_ticks = {pp.burn_ticks(table)} (want 427)", file=sys.stderr)
    if wrong(pp.busy_ticks("cpu  10 20 30 400 50 6 7 8 0 0\ncpu0 1\n") != 81):
        print(f"FAIL busy_ticks = {pp.busy_ticks('cpu  10 20 30 400 50 6 7 8')} (want 81)",
              file=sys.stderr)


def spend_self_test():
    """The bridge's spend out of a synthetic hour: transcripts read back from
    their tails, a streamed message counted once, the burn picked out by cwd,
    and the meter's rise split between the two by token weight."""
    import tempfile
    end = float(int(time.time()))
    start = end - 3600

    def rec(t, cwd, mid, out, session="s", model="claude-opus-5-5", side=False):
        stamp = dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat().replace("+00:00", "Z")
        return json.dumps({"type": "assistant", "timestamp": stamp, "cwd": cwd,
                           "sessionId": session, "isSidechain": side,
                           "message": {"id": mid, "model": model,
                                       "usage": {"output_tokens": out}}})
    with tempfile.TemporaryDirectory() as tmp:
        bridge, burn = Path(tmp, "-bridge"), Path(tmp, "-burn")
        (burn / "s1" / "subagents").mkdir(parents=True)
        bridge.mkdir()
        old = [rec(start - 600 - i, "/home", f"old{i}", 1000) for i in range(3000)]
        (bridge / "a.jsonl").write_text("\n".join(old + [
            rec(start + 60, "/home", "b1", 100), rec(start + 61, "/home", "b1", 100),
            rec(start + 900, "/home", "b2", 200),
            rec(start + 1000, "/home", "h1", 500, model="claude-haiku-4-5")]) + "\n")
        (burn / "s1.jsonl").write_text("\n".join([
            rec(start + 600, "/burn", "r1", 100, "s1"),
            rec(start + 600 + 1800, "/burn", "r2", 100, "s1")]) + "\n")
        (burn / "s1" / "subagents" / "x.jsonl").write_text(
            rec(start + 3000, "/burn", "r3", 200, "s1", side=True) + "\n")
        (burn / "s1" / "tool-results").mkdir()
        (burn / "s1" / "tool-results" / "skipped.jsonl").write_text(
            rec(start + 3100, "/home", "t1", 999999) + "\n")
        found = sorted(p.relative_to(tmp).as_posix() for p in transcripts.files(tmp))
        if wrong(found != ["-bridge/a.jsonl", "-burn/s1.jsonl", "-burn/s1/subagents/x.jsonl"]):
            print(f"FAIL transcripts.files = {found}", file=sys.stderr)
        other, mine, hours = pp.transcript_spend(tmp, "/burn", start, end)
        # An output token weighs its list price over token_prices.WEIGHT_UNIT: Opus 5.5 $20 -> 4, Haiku 4.5 $5 -> 1.
        # bridge: (100 + 200) x 4 + 500 haiku x 1; burn: 400 x 4 over 0.5h
        want = (300 * 4.0 + 500 * 1.0, 400 * 4.0, 0.5)
        if wrong(any(abs(a - b) > 1e-9 for a, b in zip((other, mine, hours), want))):
            print(f"FAIL transcript_spend = {(other, mine, hours)} (want {want})", file=sys.stderr)
        # The kept reading, and none for another burn.
        kept = pp.burn_pace.transcript_marks(tmp, "/burn", start, end, read=False)
        if wrong(kept != pp.burn_pace.transcript_marks(tmp, "/burn", start, end) or len(kept[0]) != 6):
            print(f"FAIL the kept marks = {kept}", file=sys.stderr)
        if wrong(pp.burn_pace.transcript_marks(tmp, "/other", start, end, read=False) is not None):
            print("FAIL another burn's kept marks were used", file=sys.stderr)
        # 12 points in the hour, split 1700:1600 -> the bridge's 12 x 1700/3300, the burn's 12 x 1600/3300 over 0.5 run-hours
        got = pp.split_rates((12.0, 1.0), other, mine, hours)
        want = (12.0 * 1700 / 3300, 12.0 * 1600 / 3300 / 0.5)
        if wrong(any(abs(a - b) > 1e-9 for a, b in zip(got, want))):
            print(f"FAIL split_rates = {got} (want {want})", file=sys.stderr)
    for args, want in [(((12.0, 1.0), 0, 0, 0), (12.0, None)),  # no tokens: all the bridge's
                       (((12.0, 1.0), 10, 10, 0.1), (6.0, None)),  # too few run-hours
                       ((None, 1, 1, 1), (None, None))]:
        if wrong(pp.split_rates(*args) != want):
            print(f"FAIL split_rates{args} = {pp.split_rates(*args)} (want {want})", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(report("planner spend", globals()))
