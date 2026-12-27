#!/usr/bin/env python3
"""The planner's manual resets: the slots and the plan, the renewal, the learned night, the owner away, and the rush."""
import contextlib
import json
import os
from pathlib import Path
import sys
import time

import _path  # puts tools/ on sys.path
from _check import fail, report, wrong
from _planner import _utc
import awake
import batch_hold
import footprint
import mem_gate
import burn_pace
import prereset_plan as pp
import weekly_usage

def anchor_self_test():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        old = os.environ.get("RESET_ANCHOR")
        os.environ["RESET_ANCHOR"] = str(Path(tmp) / "anchor.json")
        try:
            now = pp.RESET_RENEWS - 86400.0
            if wrong(pp.known_left(pp._read(pp.anchor_path()), [], now) is not None):
                print("FAIL a missing anchor file gave a count", file=sys.stderr)
            pp.anchor_path().write_text(json.dumps({"left": 2, "at": now - 100}))
            if wrong(pp.known_left(pp._read(pp.anchor_path()), [now - 50], now) != 1):
                print("FAIL the shared anchor is not read (2 left, 1 used since)", file=sys.stderr)
            pp.anchor_path().write_text("junk")
            if wrong(pp.known_left(pp._read(pp.anchor_path()), [], now) is not None):
                print("FAIL an unparseable anchor gave a count", file=sys.stderr)
        finally:
            if old is None:
                os.environ.pop("RESET_ANCHOR")
            else:
                os.environ["RESET_ANCHOR"] = old


def away_self_test():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        old = os.environ.get("OWNER_AWAY")
        os.environ["OWNER_AWAY"] = str(Path(tmp) / "away.json")
        home = Path(tmp)
        now = 1_000_000.0
        until = now + 4 * 86400
        try:
            if wrong(pp.owner_away(now) is not None or pp.no_manual_resets(home, now)):
                fail("a missing away file read as away")
            pp.away_path().write_text(json.dumps({"until": now + 86400, "why": "cruise"}))
            if wrong(pp.owner_away(now) != now + 86400 or not pp.no_manual_resets(home, now)):
                fail("an active away record was not read")
            rush, words = pp.rush_choice(10, until, now, pp.owner_away(now))
            if wrong(rush or "owner away until" not in words or "no manual resets planned" not in words):
                fail(f"rush_choice while away = {rush!r} {words!r} (want pacing, away words)")
            if wrong(not pp.rush_choice(10, until, now)[0]):
                fail("rush_choice at home with 10 free did not rush")
            (home / pp.RUSH).write_text("1\n")
            pp.auto_rush(home, 10, until, now, pp.owner_away(now))
            if wrong((home / pp.RUSH).exists() or not pp.natural_only(pp._read(home / pp.NATURAL_ONLY), now)):
                fail("auto_rush while away left RUSH armed or NATURAL_ONLY unwritten")
            (home / pp.NATURAL_ONLY).unlink()
            pp.away_path().write_text(json.dumps({"until": now - 1, "why": "cruise"}))
            if wrong(pp.owner_away(now) is not None or pp.no_manual_resets(home, now)):
                fail("an expired away record still read as away")
            pp.auto_rush(home, 10, until, now, pp.owner_away(now))
            if wrong(not (home / pp.RUSH).exists() or (home / pp.NATURAL_ONLY).exists()):
                fail("auto_rush with the away record expired did not rush")
            pp.away_path().write_text("junk")
            if wrong(pp.owner_away(now) is not None):
                fail("an unparseable away record read as away")
        finally:
            if old is None:
                os.environ.pop("OWNER_AWAY")
            else:
                os.environ["OWNER_AWAY"] = old


# 2026-11-01 14:01:53 UTC: weekly 43%, natural reset Wed 11-04 11:00 UTC, and
# the 14 manual resets of the trailing 30 days (10-01 23:10 just aged out).
NOW = _utc(2026, 11, 1, 14, 1, 53)


NATURAL = _utc(2026, 11, 4, 11)


USED = [_utc(2026, 10, d, h, m) for d, h, m in [
    (3, 13, 29), (4, 21, 33), (9, 21, 48), (11, 4, 0), (12, 12, 0), (16, 5, 34), (17, 17, 44),
    (19, 1, 3), (22, 22, 27), (24, 9, 44), (25, 18, 10), (26, 23, 37), (30, 4, 56), (31, 15, 14)]]


SLOTS = [NOW, USED[0] + pp.RESET_SPAN_S, USED[1] + pp.RESET_SPAN_S]  # free now, Mon 13:29, Tue 21:33 UTC


MON22 = _utc(2026, 11, 3, 6)  # Mon 22:00 Pacific


# (pct, now, natural reset, slots, capacity) -> (resets, hours to the fill, pts/h); fills within a minute
PLAN_CASES = [
    # today at the machine's 3.7 pts/h: the Tue slot's last window would need
    # 7.4 pts/h, so two resets; one window of 254 points over 69h, evenly
    ((43, NOW, NATURAL, SLOTS, 3.7), (2, 15.206, 3.683)),
    # no cap: all three, the first leg aimed at the Tue slot's corner
    ((43, NOW, NATURAL, SLOTS, None), (3, 12.240, 4.575)),
    # a machine too slow for any reset: 56 points to the natural reset
    ((43, NOW, NATURAL, SLOTS, 1.0), (0, 68.969, 0.812)),
    ((43, NOW, NATURAL, [], None), (0, 68.969, 0.812)),
    # spent with a reset free: fill now
    ((99, NOW, NATURAL, SLOTS, 3.7), (2, 0.0, 0.0)),
    # the night: a 06:00 fill waits for 07:00, 23:30 and 02:00 move back to 23:00
    ((90, MON22, MON22 + 96 * 3600, [MON22], None), (1, 9.0, 1.0)),
    ((90, MON22, MON22 + 18 * 3600, [MON22], 20.0), (1, 1.0, 9.0)),
    ((90, MON22, MON22 + 48 * 3600, [MON22], None), (1, 1.0, 9.0)),
    # ...unless 23:00 is too steep for the machine: then 07:00
    ((90, MON22, MON22 + 48 * 3600, [MON22], 8.0), (1, 9.0, 1.0)),
    # one window of 108 points in 18h is beyond 5 pts/h: no reset
    ((90, MON22, MON22 + 18 * 3600, [MON22], 5.0), (0, 18.0, 0.5)),
]


# A learned night of 22:30-06:30 Pacific (tools/awake.py's span), then the
# same with a message from the owner at 22:00 (awake now: his night starts 23:15).
LEARNED = {"span": (22.5, 30.5), "last": None}


UP_LATE = dict(LEARNED, last=MON22)


# (pct, now, natural reset, slots, capacity, sleep) -> as PLAN_CASES
SLEEP_PLAN_CASES = [
    # a 02:00 fill moves back to his 22:30 bedtime...
    ((90, MON22, MON22 + 48 * 3600, [MON22], None, LEARNED), (1, 0.5, 18.0)),
    # ...or, too steep for the machine, on to 06:30 when he is up
    ((90, MON22, MON22 + 48 * 3600, [MON22], 8.0, LEARNED), (1, 8.5, 9 / 8.5)),
    # up late: 23:15 is within the machine's reach
    ((90, MON22, MON22 + 48 * 3600, [MON22], 8.0, UP_LATE), (1, 1.25, 7.2)),
    # a fill in the afternoon stays put
    ((43, NOW, NATURAL, SLOTS, 3.7, LEARNED), (2, 15.206, 3.683)),
]


# (pct, now, end, per-run rate, bridge) -> runs
OVERNIGHT_CASES = [
    ((90, MON22, MON22 + 8 * 3600, 0.5, 1.0), 0),    # 90 + 1.5 x 8 is past 98: none
    ((60, MON22, MON22 + 8 * 3600, 0.5, 1.0), 6),    # 26 points of room over 8h at 0.5
    ((60, MON22, MON22 + 8 * 3600, 0.5, 0.0), 9),    # no bridge: 38 points
    ((60, MON22, MON22 + 8 * 3600, None, 1.0), None),
]


# (pct, now, hours to the reset, plan, rate, bridge, sleep) -> night_guard
NOON = MON22 - 10 * 3600


GUARD_CASES = [
    # the plan fills at 21:00, before his 22:30 bedtime: no guard
    ((60, NOON, 60, (1, MON22 - 3600, 4.0), 0.5, 1.0, LEARNED), None),
    # it fills at 07:00 tomorrow: 18.5h to his 06:30 wake, 38 - 1.5 x 18.5 = 10.25 points, 1 run
    ((60, NOON, 60, (1, MON22 + 9 * 3600, 4.0), 0.5, 1.0, LEARNED), (1, MON22 + 8.5 * 3600)),
    # no reset planned and the natural one at 03:00: guarded to the reset, 38 - 22.5 points
    ((60, NOON, 15, (0, NOON + 15 * 3600, 2.0), 0.5, 1.0, LEARNED), (2, NOON + 15 * 3600)),
    # 11-17 at noon: 24%, a 03:00 reset, the bridge at 3.6 pts/h, 0.3 a run-hour. 1.5x over all
    # 15h read 107% and 0 runs; 1x until 22:30 and 1.5x after leaves 10.3 points, 2 runs
    ((24, NOON, 15, (0, NOON + 15 * 3600, 5.0), 0.3, 3.6, LEARNED), (2, NOON + 15 * 3600)),
    ((None, NOON, 15, None, 0.5, 1.0, LEARNED), None),
    # rushing at noon, 60%, the plan paced to fill at 07:00 tomorrow: flat out at 10 pts/h the
    # meter is full in 3.8h, long before his 22:30 bedtime, so no cap...
    ((60, NOON, 60, (1, MON22 + 9 * 3600, 4.0), 0.5, 1.0, LEARNED, False, 10.0), None),
    # ...but at 2 pts/h it cannot be, and the cap holds as without a rush
    ((60, NOON, 60, (1, MON22 + 9 * 3600, 4.0), 0.5, 1.0, LEARNED, False, 2.0),
     (1, MON22 + 8.5 * 3600)),
    # 2 pts/h until his wake is past the room: 0 while the cloud batches' part is unknown...
    ((60, NOON, 60, (1, MON22 + 9 * 3600, 4.0), 0.5, 2.0, LEARNED, False, None, None), (0, MON22 + 8.5 * 3600)),
    # ...1 run when 1 of the 2 is theirs, which stops with the burn
    ((60, NOON, 60, (1, MON22 + 9 * 3600, 4.0), 0.5, 2.0, LEARNED, False, None, 1.0), (1, MON22 + 8.5 * 3600)),
    # the bridge's own 2 pts/h still gives 0
    ((60, NOON, 60, (1, MON22 + 9 * 3600, 4.0), 0.5, 3.0, LEARNED, False, None, 1.0), (0, MON22 + 8.5 * 3600)),
    # more reported for the cloud than the bridge read: none of it reserved, never under zero
    ((60, NOON, 60, (1, MON22 + 9 * 3600, 4.0), 0.5, 1.0, LEARNED, False, None, 3.0), (4, MON22 + 8.5 * 3600)),
    # 8 points still to come from the batches out: charged once, and the run is gone
    ((60, NOON, 60, (1, MON22 + 9 * 3600, 4.0), 0.5, 2.0, LEARNED, False, None, 1.0, 8.0), (0, MON22 + 8.5 * 3600)),
]


def sleep_self_test():
    """The plan around a learned night, the overnight cap and its guard."""
    for args, (k, hours, rate) in SLEEP_PLAN_CASES:
        got = pp.reset_plan(*args)
        if (wrong(got[0] != k or abs((got[1] - args[1]) / 3600 - hours) > 1 / 60
                or abs(got[2] - rate) > 0.01)):
            print(f"FAIL reset_plan{args[0], args[4], args[5]} = ({got[0]}, "
                  f"{(got[1] - args[1]) / 3600:.3f}h, {got[2]:.3f}) (want ({k}, {hours}h, {rate}))",
                  file=sys.stderr)
    for fn, cases in [(pp.overnight_cap, OVERNIGHT_CASES), (pp.night_guard, GUARD_CASES)]:
        for args, want in cases:
            if wrong(fn(*args) != want):
                print(f"FAIL {fn.__name__}{args} = {fn(*args)} (want {want})", file=sys.stderr)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:  # the 99% wake waits for his learned morning
        said = []
        for now, sent in [(MON22 + 3600, 0), (MON22 + 8.6 * 3600, 1)]:
            before = len(said)
            pp.rush_notify(Path(tmp), "weekly", 99, said.append, now, True, sleep=LEARNED)
            if wrong(len(said) - before != sent):
                print(f"FAIL rush_notify at {now} sent {len(said) - before} (want {sent})",
                      file=sys.stderr)


def fill_by_self_test():
    """The owner-stated fill hour: guarded to it at the plain bridge rate; expired or absent, as before."""
    for text, want in [("2000", 2000.0), ("1000", None), ("", None), (None, None), ("x", None)]:
        if wrong(pp.fill_by(text, 1500.0) != want):
            fail(f"fill_by({text!r}) = {pp.fill_by(text, 1500.0)} (want {want})")
    stated = NOON + 8 * 3600
    plan = (1, stated, 4.0)
    args = (60, NOON, 60, plan, 0.5, 1.0, LEARNED)
    # 98 - 1 - 60 - 8h x 1.0 = 29 points over 8h at 0.5: 7 runs, also where the target was natural
    for natural in (False, True):
        got = pp.night_guard(*args, natural, stated=stated)
        if wrong(got != (int((pp.EXHAUSTED - pp.NIGHT_GUARD - 60 - 8) / 4), stated)):
            fail(f"night_guard with a stated hour (natural={natural}) = {got}")
    for gone in (NOON - 60, None):
        if wrong(pp.night_guard(*args, stated=gone) != pp.night_guard(*args)):
            fail(f"night_guard with stated={gone} differs from none")
    why = pp.why_width(0, 5, None, None, None, None, (0, stated), stated=stated)
    if wrong(not (pp.held_by_plan(why) and "stated fill hour" in why and pp.abt(stated) in why)):
        fail(f"why_width with a stated hour = {why!r}")


def reset_self_test():
    """Manual resets read off the CSV, the slots they leave, the plan, the
    night, and the 99% wake held for the morning."""
    row = "{:.0f},seven_day,{},{:.0f}\n"
    week = 7 * 86400
    csv = "".join(row.format(*r) for r in [
        (0, 98, 200), (300, 0, 2 * week),            # natural: the drop lands on resets_at
        (600, 100, 2 * week), (900, 0, 2 * week),    # manual
        (1200, 40, 2 * week), (1500, 25, 2 * week),  # a 15-point dip is no reset
        (1800, 100, 2 * week), (2100, 0, 3 * week)])  # manual, resets_at moved
    for args, want in [((csv,), [900.0, 2100.0]), ((csv, 1000), [2100.0]),
                       (("garbage",), []), ((None,), [])]:
        if wrong(pp.manual_resets(*args) != want):
            fail(f"manual_resets{args[1:]} = {pp.manual_resets(*args)} (want {want})")
    for text, want in [("2000", True), ("1000", False), ("", False), (None, False), ("x", False)]:
        if wrong(pp.natural_only(text, 1500.0) != want):
            fail(f"natural_only({text!r}) = {not want} (want {want})")
    a_night = (50.0, 1000.0, 20.0, (0, 1000.0 + 20 * 3600, 2.0), 1.0, 1.0, None)
    if wrong(pp.night_guard(*a_night, natural=True) is not None):
        fail("night_guard holds the meter when the target is the natural reset")
    for args, want in [((USED, NOW, 15), [NOW]), ((USED[2:], NOW, 15), [NOW] * 3),
                       ((USED + [NOW - 60], NOW, 15), []),  # 15 used: none until the renewal
                       (([], NOW, 2), [NOW, NOW])]:
        if wrong(pp.reset_slots(*args) != want):
            fail(f"reset_slots of {len(args[0])} = {pp.reset_slots(*args)} (want {want})")
    start = pp.RESET_RENEWS
    for left, at, used, want in [(1, 1000, [], 1),
                                 (1, 1000, [1500.0], 0),         # one spent since his word
                                 (3, 1000, [900.0, 1500.0], 2),
                                 (1, 1000, [900.0], 1),          # before his word: counted in it
                                 (0, -1, [], None),              # said before the allowance renewed
                                 ("nope", 1000, [], None)]:
        text = json.dumps({"left": left, "at": start + at})
        got = pp.known_left(text, [start + t for t in used], start + 2000.0)
        if wrong(got != want):
            fail(f"known_left(left {left} at {at}, {used}) = {got} (want {want})")
    if wrong(pp.known_left(None, [], start) is not None):
        fail("known_left with no anchor gave a count")
    if wrong(pp.spendable(pp.capped_slots(SLOTS, 1)) != [] or pp.capped_slots(SLOTS, 2) != SLOTS[:2] \
            or pp.capped_slots(SLOTS, None) != SLOTS or pp.spendable(pp.capped_slots(SLOTS, 0)) != []):
        fail("capped_slots does not hold the owner's count (1 left: nothing spendable)")
    for args, (k, hours, rate) in PLAN_CASES:
        got = pp.reset_plan(*args)
        if (wrong(got[0] != k or abs((got[1] - args[1]) / 3600 - hours) > 1 / 60
                or abs(got[2] - rate) > 0.01)):
            fail(f"reset_plan{args[0], args[4]} = ({got[0]}, {(got[1] - args[1]) / 3600:.3f}h, "
                 f"{got[2]:.3f}) (want ({k}, {hours}h, {rate}))")
    for args, want in [(((2, NOW, 0), SLOTS, NOW), True),
                       (((2, NOW + 3600, 1), SLOTS, NOW), False),  # not full yet
                       (((0, NOW, 0), SLOTS, NOW), False),         # no reset planned
                       (((1, NOW, 0), SLOTS[1:], NOW), False),     # none free now
                       ((None, [], NOW), False)]:
        if wrong(pp.reset_due(*args) != want):
            fail(f"reset_due{args} = {pp.reset_due(*args)} (want {want})")
    for when, want in [(_utc(2026, 11, 3, 6, 59), False), (_utc(2026, 11, 3, 7), True),
                       (_utc(2026, 11, 3, 14, 59), True), (_utc(2026, 11, 3, 15), False)]:
        if wrong(pp.quiet(when) != want):
            fail(f"quiet({when}) = {pp.quiet(when)} (want {want})")
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        said = []
        night, morning = _utc(2026, 11, 3, 10), _utc(2026, 11, 3, 15, 5)
        for pct, now, due, sent in [(99, morning, False, 0),  # no reset free: no wake
                                    (99, night, True, 0),     # 02:00 Pacific: held
                                    (99, morning, True, 1),   # 07:05: woken
                                    (99, morning, True, 0)]:  # once
            before = len(said)
            pp.rush_notify(Path(tmp), "weekly", pct, said.append, now, due)
            if wrong(len(said) - before != sent):
                fail(f"rush_notify({pct}, {now}, due={due}) sent {len(said) - before} (want {sent})")


def renewal_self_test():
    """The allowance's fixed windows, and the pace to a renewal due before the natural reset."""
    import io
    import tempfile

    renews, hour, span = pp.RESET_RENEWS, 3600, pp.RESET_SPAN_S
    for t, want in [(renews - 1, renews), (renews, renews + span), (renews - span, renews),
                    (renews - span - 1, renews - span), (renews + 2 * span + 5, renews + 3 * span)]:
        if wrong(pp.renewal(t) != want):
            fail(f"renewal({t}) = {pp.renewal(t)} (want {want})")
    now, until = renews - 20 * hour, renews + 15 * hour
    morning = {"span": (22.5, 30.5), "last": None}            # up at 12:00 Pacific, when it renews
    night = {"span": (11.0, 14.0), "last": None}              # asleep then, up two hours later
    for args, want in [((now, until, morning), renews),
                       ((now, renews - hour, morning), None),  # the natural reset comes first
                       ((now, until, morning, now + 60), None),  # away: nobody to press it
                       ((now, until, night), renews + 2 * hour),
                       ((now, renews + hour, night), None),    # asleep until past the natural reset
                       ((renews, until, morning), None)]:      # renewed: the next is a window away
        if wrong(pp.renewal_aim(*args) != want):
            fail(f"renewal_aim{args} = {pp.renewal_aim(*args)} (want {want})")
    allowed, burn_pace.MANUAL_RESETS = pp.MANUAL_RESETS, pp.MANUAL_RESERVE
    try:
        if wrong(pp.renewal_aim(now, until, morning) is not None):
            fail("renewal_aim counts on a reset that would be kept in reserve")
    finally:
        burn_pace.MANUAL_RESETS = allowed
    # width() end to end on 12-21's numbers: 19%, 0.43 points a run-hour, 2.2 an hour elsewhere,
    # none left. 80 points less 20 h of the others' spend is 4 runs; to the natural reset, 0.
    stand_ins = {
        "usage_pct": lambda _g: meter["pct"], "resets_in_hours": lambda _g: ((until - meter["now"]) / hour, None)}
    planner = {"cpu_load": lambda _state: None, "bridge_spend": lambda *_a: pp.Spend(meter["short"], meter["mean"], 0.43, True, False),
               "_read": lambda path, real=pp._read: "" if str(path) == str(weekly_usage.SAMPLE_CSV_PATH) else real(path)}
    meter = {}
    saved = {k: getattr(weekly_usage, k) for k in stand_ins}, {k: vars(burn_pace)[k] for k in planner}
    env = {k: os.environ.get(k) for k in ("CT_MAIN_CHECKOUT", "RESET_ANCHOR", "OWNER_AWAY", "CT_PRERESET_PAUSE")}
    clock, load, hours = time.time, awake.load, footprint.closed
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(CT_MAIN_CHECKOUT=tmp, RESET_ANCHOR=str(Path(tmp) / "anchor.json"),
                          OWNER_AWAY=str(Path(tmp) / "away.json"))
        pp.anchor_path().write_text(json.dumps({"left": 0, "at": renews - 5 * 86400}))
        for k, v in stand_ins.items():
            setattr(weekly_usage, k, v)
        vars(burn_pace).update(planner)
        awake.load = lambda *_a, **_k: morning
        try:
            for at, pct, (short, mean), away, need, words in [
                    (now, 19, (0.3, 2.2), None, 4, "manual resets renew; 0 of"),
                    (now, 19, (0.3, 2.2), until, 0, "owner away until"),   # paced to the natural reset
                    (now, 99, (0.3, 2.2), None, 0, "manual resets renew; 0 of"),  # hit early: it waits
                    # his night, others at 3 an hour: a pace of 6 runs held to 1 so he does not wake locked out
                    (renews - 13 * hour, 60, (3.0, 0.5), None, 1, "overnight 1"),
                    # renewed: his old count of 0 is void, and the pace is to the natural reset
                    (renews + 60, 45, (0.3, 2.2), None, 3, f"{pp.MANUAL_RESETS} of {pp.MANUAL_RESETS} manual resets left")]:
                meter.update(now=at, pct=pct, short=short, mean=mean)
                time.time = lambda at=at: at
                pp.away_path().write_text(json.dumps({"until": away or 0}))
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    pp.width("5")
                got = json.loads((Path(tmp) / mem_gate.BURN_STATE).read_text())["need"]
                if wrong(got != need or words not in err.getvalue()):
                    fail(f"width() {(at - renews) / hour:g}h from the renewal at {pct}% needs {got} "
                         f"(want {need}, {words!r}): {err.getvalue()}")
            # The burn limit (tools/batch_hold.py limit): 4 runs of need held to 2, to 0 from its
            # percentage, and to nothing once its time is up. The runs anywhere, the cloud's, are held
            # by the percentage alone, not by this machine's number of runs or its hours.
            os.environ["CT_PRERESET_PAUSE"] = str(Path(tmp) / "prereset.pause")
            pp.away_path().write_text(json.dumps({"until": 0}))
            for pct, ends, runs, shut, need, anywhere in [
                    (19, now + hour, 2, False, 2, 4), (65, now + hour, 2, False, 0, 0), (19, now, 2, False, 4, 4),
                    (19, now + hour, 0, False, 0, 4), (19, now, 2, True, 0, 4), (65, now + hour, 2, True, 0, 0)]:
                footprint.closed = lambda *_, shut=shut: shut
                batch_hold.limit_path().write_text(json.dumps({"runs": runs, "from_pct": 65, "until": ends}))
                meter.update(now=now, pct=pct, short=0.3, mean=2.2)
                time.time = lambda: now
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    here, pace = pp.widths("5", 0)
                if wrong((need == 0 and here != 0) or pace != anywhere or shut != ("home hours 0, " in err.getvalue())):
                    fail(f"widths() at {pct}% under a burn limit of {runs}, closed {shut}, = {here}, {pace} "
                         f"(want {need or "some"}, {anywhere}): {err.getvalue()}")
                got = json.loads((Path(tmp) / mem_gate.BURN_STATE).read_text())["need"]
                if wrong(got != need):
                    fail(f"width() at {pct}% under a burn limit of 2 needs {got} (want {need}): {err.getvalue()}")
        finally:
            time.time, awake.load, footprint.closed = clock, load, hours
            for k, v in saved[0].items():
                setattr(weekly_usage, k, v)
            vars(burn_pace).update(saved[1])
            for k, v in env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def free_days_self_test():
    """In the owner's free days nothing is held back before his bedtime; from it on, and once they end, the guard holds."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        old = os.environ.get("CT_PRERESET_PAUSE")
        os.environ["CT_PRERESET_PAUSE"] = str(Path(tmp) / "prereset.pause")
        try:
            bed = MON22 + 1800
            for free, now, held in [(None, NOON, True), (NOON + 60, NOON, False), (NOON - 60, NOON, True),
                                    (MON22 + 9 * 3600, bed + 60, True), ("soon", NOON, True)]:
                path = batch_hold.free_days_path()
                path.unlink(missing_ok=True)
                if free is not None:
                    path.write_text(f"{free}\n")
                got = pp.night_guard(60, now, 60, (1, MON22 + 9 * 3600, 4.0), 0.5, 1.0, LEARNED)
                if wrong((got is not None) != held):
                    print(f"FAIL free days until {free}, at {now}: guard {got} (want held: {held})", file=sys.stderr)
        finally:
            if old is None:
                os.environ.pop("CT_PRERESET_PAUSE", None)
            else:
                os.environ["CT_PRERESET_PAUSE"] = old


if __name__ == "__main__":
    sys.exit(report("planner resets", globals()))
