#!/usr/bin/env python3
# Does tools/unit_profile.py fold a stack into counts by our own functions (innermost, chain) and the very innermost frame, write
# one JSON line when a unit ends (once, to the file given, names only), rotate the file once past its size cap, swallow its own
# errors, stay off with CT_UNIT_PROFILE=0, and report shares of wall time by function, paper-decade and slow/fast reads?
#
#     python3 tests/test_unit_profile.py
import collections
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import _path  # puts tools/ on sys.path

import unit_profile as U

tmp = Path(tempfile.mkdtemp())
U.FILE = tmp / "unit_profile.jsonl"
HERE = os.path.dirname(os.path.realpath(__file__)) + os.sep
U._TOOLS = HERE  # this file stands for "our own code"
fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        print(f"FAIL {what}: want [{want}] got [{got}]")
        fails += 1


def reset():
    U._STATE.clear()
    U._STATE["on"] = False


def inner_work(sec):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        sum(range(1000))


def outer_work(sec):
    inner_work(sec)


# fold(): our own frames only in inner and chain, the innermost frame of all in leaf.
counts = {k: collections.Counter() for k in ("inner", "chain", "leaf")}


def folded():
    import sys as _s
    U.fold(_s._getframe(), counts)


def caller():
    folded()


caller()
check("inner is the innermost own function", {"test_unit_profile:folded": 1}, dict(counts["inner"]))
check("chain runs outermost first, ours only", True,
      list(counts["chain"])[0].endswith("test_unit_profile:caller>test_unit_profile:folded"))
check("leaf is the innermost frame", {"test_unit_profile:folded": 1}, dict(counts["leaf"]))

# start() ... finish(): one line, once.
out = tmp / "one.jsonl"
reset()
U.start({"rel": "GaleTelegraph1962UKEnglish/1962-11-27", "paper": "telegraph", "kind": "read", "reason": "why", "secret": "x"}, every=0.05)
outer_work(0.5)
U.finish(0, path=out)
U.finish(0, path=out)
lines = out.read_text().splitlines()
check("one line, written once", 1, len(lines))
rec = json.loads(lines[0])
check("the unit's names", ("GaleTelegraph1962UKEnglish/1962-11-27", "telegraph", "read", "why", 0),
      (rec["unit"], rec["paper"], rec["kind"], rec["reason"], rec["exit"]))
check("samples taken", True, 2 <= rec["samples"] <= 14)
check("the busy function is innermost", True, "test_unit_profile:inner_work" in rec["inner"])
check("the chain holds its caller", True, any("outer_work>test_unit_profile:inner_work" in k for k in rec["chain"]))
check("only names: no path in the line", False, "/" in json.dumps({k: rec[k] for k in ("inner", "chain", "leaf")}))
check("wall seconds", True, 0.4 <= rec["wall"] < 5)

# The maps keep the KEEP most common.
state = {"unit": {}, "start": time.monotonic(), "samples": 0,
         "counts": {"inner": collections.Counter({f"m:f{i}": i + 1 for i in range(100)}), "chain": collections.Counter(), "leaf": collections.Counter()}}
check("a map keeps its most common", (U.KEEP, "m:f99"), (len(U.line_of(state)["inner"]), next(iter(U.line_of(state)["inner"]))))

# Off by CT_UNIT_PROFILE=0.
reset()
os.environ["CT_UNIT_PROFILE"] = "0"
U.start({"rel": "x"}, every=0.05)
U.finish(0, path=tmp / "off.jsonl")
del os.environ["CT_UNIT_PROFILE"]
check("CT_UNIT_PROFILE=0 writes nothing", False, (tmp / "off.jsonl").exists())

# Errors are swallowed: an unwritable path, a junk unit.
reset()
U.start("not a dict", every=0.05)
U.finish(0, path=tmp / "one.jsonl" / "below a file")
check("an error inside is swallowed", True, True)
reset()

# Rotation once past the cap.
big = tmp / "big.jsonl"
old = U.MAX_BYTES
U.MAX_BYTES = 100
for i in range(5):
    U.append({"i": i, "pad": "x" * 60}, big)
U.MAX_BYTES = old
check("rotated once: the current file and one older", True, big.exists() and Path(str(big) + ".1").exists()
      and not Path(str(big) + ".2").exists())
check("the current file starts again", True, len(big.read_text().splitlines()) < 5)

# report(): shares by function, by decade, slow/fast.
now = time.time()
recs = [
    {"at": now, "kind": "read", "unit": "GaleTelegraph1962UKEnglish/1962-11-27", "wall": 600, "samples": 10, "inner": {"a:slow": 8, "b:x": 2}},
    {"at": now, "kind": "read", "unit": "GaleTelegraph1965UKEnglish/1965-01-02", "wall": 100, "samples": 10, "inner": {"a:fast": 10}},
    {"at": now, "kind": "scan", "unit": "GaleTelegraph1965UKEnglish/1965-01-03", "wall": 999, "samples": 1, "inner": {"z:no": 1}},
    {"at": now - 10 * 3600, "kind": "read", "unit": "GaleTimes1930UKEnglish/1930-01-01", "wall": 50, "samples": 5, "inner": {"c:old": 5}},
]
p = tmp / "rep.jsonl"
p.write_text("\n".join(json.dumps(r) for r in recs) + "\n")
check("decade of a read", "GaleTelegraph 1960s", U.decade_of(recs[0]))
got = U.shares(recs[:2])
check("shares of wall time by function", (0.6857, 0.1714, 0.1429), (round(got["a:slow"], 4), round(got["b:x"], 4), round(got["a:fast"], 4)))
lines = []
U.report(1, out=lines.append, paths=[str(p)], now=now + 1)
text = "\n".join(lines)
check("report: reads only, within the hours", ("2 reads", False), (text.split(" reads")[0] + " reads", "c:old" in text or "z:no" in text))
check("report: split by decade and by 300 s", True, "GaleTelegraph 1960s, reads over 300 s" in text and "reads under 300 s" in text)

print("FAIL" if fails else "all ok")
sys.exit(1 if fails else 0)
