#!/usr/bin/env python3
# Is a read priced by its slot and card seconds (unit_value.price), and does a reread wait only when its reason, at its paper-decade,
# is measured to write fewer new puzzles per priced second than never-read pages, with the benefit of one standard error to
# a group with few reads (unit_value.held)?
#
#     python3 tests/test_unit_value.py
#
# Pure: rows are lists, the store is a file in a temp dir, the clock is a number.
import os
import tempfile

import _path  # puts tools/ on sys.path
import first_reads as F
import unit_value as V

F._SHAPES_LOADED.append(True)
F._SHAPES.clear()
fails = []


def check(name, ok, *detail):
    if not ok:
        fails.append(name)
        print("FAIL", name, *detail)


NEVER = ("never read",)
DOWN = "page whose Down clues lost their line ends"
OTHER = "page whose clue window cut its column"
SUN, TEL, IND = "GaleSundayTimes 1950s", "GaleTelegraph 1950s", "GaleIndependent 2000s"

# price: no card measured is the slot seconds; an average read (card per slot second at the ratio) costs its slot seconds; a read
# with twice the average card time costs 1.5 times its slot seconds.
check("price without card", V.price(100, 50, None) == 100.0 and V.price(100, 50, 0) == 100.0)
check("average read costs its slot seconds", abs(V.price(100, 10, 0.1) - 100.0) < 1e-9, V.price(100, 10, 0.1))
check("card-heavy read costs more", abs(V.price(100, 20, 0.1) - 150.0) < 1e-9)
check("card-free read costs half", abs(V.price(100, 0, 0.1) - 50.0) < 1e-9)

# fold_card: the ms of the answered asks, by edition rel; an ask without the timings (older lines) adds nothing.
acc = {}
for raw in (b"15:32:36 vlm ask telegraph/GaleTelegraph1937UKEnglish/1937-08-05 read 4a43865b7648 why=pick:1d q=6.5 s=6.1 px=410x1028 pn=733 pms=1186 gn=33 gms=1270",
            b"15:33:56 vlm ask telegraph/GaleTelegraph1937UKEnglish/1937-08-05 pick 4fc632fae4d2 why=pick:17d q=2.3 s=59.6 px=1536x1224 pn=2012 pms=3681 gn=15 gms=544",
            b"09:28:44 vlm ask ft/GaleFT2009UKEnglish/2009-05-16 read c1dfee3355f0 why=fallback:grid-not-image",
            b"21:03:51 vlm ask ? read f9690398ca50"):
    V.fold_card(acc, raw)
check("fold_card", list(acc) == ["GaleTelegraph1937UKEnglish/1937-08-05"] and abs(acc["GaleTelegraph1937UKEnglish/1937-08-05"] - 6.681) < 1e-9, acc)


def rows_of(spec):
    """spec: [(reason, group, reads, new each, priced seconds each)] as rows [when, reason, group, new, priced]."""
    return [[0, r, g, n, secs] for r, g, k, n, secs in spec for _ in range(k)]


# 12-17: Down clues at Sunday Times, a hundred reads of 400 s writing 2 new puzzles; never-read pages write about half a puzzle an hour.
rows = rows_of([("never read", TEL, 50, 0.2, 1800), ("never read", TEL, 50, 0, 1800),     # 10 new in 50 h: 0.2 an hour
                (DOWN, SUN, 118, 0, 400), (DOWN, SUN, 2, 1, 400), (DOWN, TEL, 3, 1, 300),
                (OTHER, TEL, 20, 1, 300), (OTHER, IND, 5, 1, 300)])
rows = [[w, r, g, int(n), s] for w, r, g, n, s in rows]
rows += [[0, "never read", TEL, 1, 1800]] * 30
bar = V.never_rate(rows, NEVER)
check("never rate measured", bar is not None and bar > 0, bar)
check("Down at Sunday Times held: 2 new in 120 reads", V.held(rows, DOWN, SUN, NEVER), V.reason_group_bounds(rows, DOWN, SUN), bar)
check("a reason that pays here is not held", not V.held(rows, OTHER, TEL, NEVER), V.reason_group_bounds(rows, OTHER, TEL), bar)
check("a group with no reads inherits its reason, optimism lifts it", not V.held(rows, OTHER, "GaleFT 1960s", NEVER))
check("an unseen reason is not held", not V.held(rows, "page never seen", SUN, NEVER))
check("no never-read reads measured: nothing held", not V.held([r for r in rows if r[1] != "never read"], DOWN, SUN, NEVER))
check("no rows: nothing held", not V.held([], DOWN, SUN, NEVER))
# one read at one group is no verdict: a single failed read of a reason that pays elsewhere does not hold the group
few = rows + [[0, OTHER, IND, 0, 300]]
check("one failed read is no verdict", not V.held(few, OTHER, IND, NEVER), V.reason_group_bounds(few, OTHER, IND), bar)
# more reads at the same group, none writing, settle it
many = rows + [[0, OTHER, IND, 0, 300]] * 400
check("many failed reads settle it", V.held(many, OTHER, IND, NEVER), V.reason_group_bounds(many, OTHER, IND), V.never_rate(many, NEVER))
# the other group of the same reason is not held by it
check("the same reason elsewhere stands", not V.held(many, OTHER, TEL, NEVER))

off = V.UnitValue(12, file=lambda: os.path.join(tempfile.mkdtemp(), "uv.json"), card_price=False)
off.note(DOWN, SUN, 0, 100, 10)
check("card price off: slot seconds", off.ratio() is None and off.priced(100, 50) == 100.0)

# the store: a ratio once a card second is noted, rows priced at their time, kept in a file, old rows left
d = tempfile.mkdtemp()
clock = [1000.0]
u = V.UnitValue(12, file=lambda: os.path.join(d, "uv.json"), clock=lambda: clock[0], card_price=True)
check("no ratio at first", u.ratio() is None and u.priced(100, 50) == 100.0)
check("first note priced at slot seconds", u.note(DOWN, SUN, 0, 100, 10) == 100.0)
check("ratio is card per slot second", abs(u.ratio() - 0.1) < 1e-9)
check("priced now", abs(u.priced(100, 20) - 150.0) < 1e-9)
again = V.UnitValue(12, file=lambda: os.path.join(d, "uv.json"), clock=lambda: clock[0], card_price=True)
again.load()
check("rows kept in the file", len(again.rows) == 1 and again.rows[0][1] == DOWN, again.rows)
clock[0] += 13 * 3600
u.note(OTHER, TEL, 1, 100, 0)
check("rows older than the window leave", len(u.rows) == 1 and u.rows[0][1] == OTHER, u.rows)

# first_reads.value takes priced seconds: a group whose pages spool many asks falls behind one that takes the same slot time without
TEL30, TEL50 = "GaleTelegraph 1930s", "GaleTelegraph 1950s"
slot, ratio = 220.0, 0.08
heavy = V.price(slot, 110.0, ratio)  # 1930s: 110 card seconds a page
light = V.price(slot, 5.0, ratio)
order = {TEL30: [3, 6, 3, 6 * heavy / 3600, 6], TEL50: [3, 6, 3, 6 * light / 3600, 6]}
check("card-heavy group ranks below the same yield with little card time", F.value(order, TEL30) < F.value(order, TEL50), F.value(order, TEL30), F.value(order, TEL50))
slots = {TEL30: [3, 6, 3, 6 * slot / 3600, 6], TEL50: [3, 6, 3, 6 * slot / 3600, 6]}
check("by slot seconds alone they tie", abs(F.value(slots, TEL30) - F.value(slots, TEL50)) < 1e-9)


# The walk: fix_held asks value_held of a fix reread and of a correcting reread that adds puzzles, and a reason that only corrects is
# never held by it (corrects_only), whatever never-read pays.
import io
import contextlib
import types

with contextlib.redirect_stdout(io.StringIO()):
    import edition_queue as eq

def owner(name):
    return next(c for c in vars(eq).values() if isinstance(c, type) and name in vars(c))

PURE, ADDS, FIXR = "pure correction reason", "correcting reason that adds", "fix reason that pays little"
eq.CORRECTS_HELD = frozenset(eq.CORRECTS_HELD | {PURE, ADDS})
eq.is_fix_reread = lambda unit: unit.get("reason") == FIXR
rows = ([[0, "never read", TEL, 1, 1800]] * 40 + [[0, "never read", TEL, 0, 1800]] * 40
        + [[0, PURE, "GaleTimes 1930s", 0, 400]] * 200 + [[0, ADDS, SUN, 0, 400]] * 300 + [[0, ADDS, TEL, 1, 400]] * 3
        + [[0, FIXR, SUN, 0, 400]] * 300 + [[0, FIXR, TEL, 1, 400]] * 3)
uv = V.UnitValue(12, file=lambda: os.path.join(tempfile.mkdtemp(), "uv.json"), card_price=False)
uv.loaded = True
uv.rows = [r + [r[4], 0.0] for r in [[1, r[1], r[2], r[3], r[4]] for r in rows]]
uv.clock = lambda: 2.0
eq.UNIT_VALUE = uv
calls = []
real_held = uv.held
uv.held = lambda *a: calls.append(a[:2]) or real_held(*a)
me = types.SimpleNamespace(idle_relax=0, value_waits={}, never_read_waits=lambda: True, fix_yields=lambda v: False,
                           corrections_capped=lambda v: False, fix_split=None, fix_live_by={}, fix_exploring=0,
                           new_reads_wait=lambda: True, ceiling_left=8, never_live=0, waited_live=0, never_floor=1)
for name in ("value_held", "fix_held"):
    setattr(me, name, getattr(owner(name), name).__get__(me))
eq.fix_capped = lambda *a: False
eq.solution_unit = lambda unit: False
eq.never_read_unit = lambda unit: False
eq.reads_class = lambda unit: "fix"


def unit(reason):
    return {"kind": "read", "reason": reason, "rel": "GaleSundayTimes1954UKEnglish/1954-03-07", "paper": "galesundaytimes"}


check("a fix reread is asked of value_held and held", me.fix_held(unit(FIXR)) and calls and calls[-1][0] == FIXR, calls)
n = len(calls)
check("a pure correction is asked but not held", not me.fix_held(unit(PURE)) and len(calls) == n + 1, calls[n:])
check("a correcting reason that adds puzzles is judged by what it pays", me.fix_held(unit(ADDS)))
me.idle_relax = 1
check("it gives way once a walk leaves slots empty", not me.fix_held(unit(FIXR)))

if fails:
    raise SystemExit(f"{len(fails)} failed: {fails}")
print("ok walk")
