"""Plain script: the write gate (puzzle_integrity.check_new_date) orders a write against Held.steady's neighbours, so a
lone misnumbered stray (telegraph-18237 filed 1984-09-26, really ~18257) does not refuse a correct neighbour's write,
and a real out-of-order write is still refused. Run: python tests/test_write_gate_steady.py"""
import datetime
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
import puzzle_integrity as pi
import puzzle_paths

root = Path(tempfile.mkdtemp())
puzzle_paths.PUZZLE_DIR = root
folder = root / "telegraph" / "1984"
folder.mkdir(parents=True)
start = datetime.date(1984, 8, 20)
days = [start + datetime.timedelta(days=i) for i in range(0, 50) if (start + datetime.timedelta(days=i)).weekday() != 6]


def put(n, day):
    (folder / f"telegraph-{n}.json").write_text(json.dumps({"id": f"telegraph-{n}", "number": n, "date": day.isoformat()}))


real = {}
for d in days:
    real[fa.TELEGRAPH.expected(d)] = d
stray_day = days[-5]
stray_n = fa.TELEGRAPH.expected(stray_day) - 20
for n, d in real.items():
    if n != fa.TELEGRAPH.expected(stray_day):
        put(n, d)
put(stray_n, stray_day)  # the stray: a lone number 20 off both flanks, dated like the page it was misread from
assert stray_n not in fa.steady_held(fa.Held({n: d for n, d in real.items() if n != fa.TELEGRAPH.expected(stray_day)}
                                              | {stray_n: stray_day}), fa.TELEGRAPH)


def mk(n, d):
    return {"id": f"telegraph-{n}", "number": n, "date": d.isoformat()}


def verdict(p):
    try:
        pi.refuse_misdated_write(p)
        return "allowed"
    except pi.RefusedWrite:
        return "refused"


neighbour = stray_n + 1
nd = real[neighbour]
raw_below, raw_above = pi.filed_neighbours(mk(neighbour, nd))
assert raw_below and raw_below[0] == stray_n, raw_below  # the raw gate's nearest number below is the stray
steady = pi.steady_numbers(mk(neighbour, nd))
assert stray_n not in steady and len(steady) > 20, steady
assert pi._order_flags(nd, "x", raw_below, raw_above), "the raw order check refuses it"
assert verdict(mk(neighbour, nd)) == "allowed"
# a genuinely misordered write (dated well before its steady lower neighbour) is still refused
assert verdict(mk(sorted(real)[20] + 0, days[2])) == "refused"
# the stray's file is untouched
assert json.loads((folder / f"telegraph-{stray_n}.json").read_text())["date"] == stray_day.isoformat()
print("OK")
