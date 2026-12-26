#!/usr/bin/env python3
"""How wide the pre-reset backfill runs, and in what order it takes the queue.

The job's goal is the paced meter spent to EXHAUSTED right at its reset (aim_hours):
quota left on a window when it turns over is gone, and quota spent early locks
the owner's rooms out until it turns over. Interactive bridge work comes first, so
the burn takes only what would otherwise be wasted. It keeps in flight the
width that would spend, evenly until the reset, what it has left
after the bridge's own projected spend (paced_need), and no more than the
machine has free once everything else on it is counted: memory over the size
of a run, and idle cores over a run's measured CPU.

The meter paced is the weekly one. The owner may also reset it by hand
MANUAL_RESETS times in each fixed 30-day window (the natural reset stays put), so the need's
deadline is not always the natural reset: reset_plan takes the manual resets
left in this window (used_resets reads those used off usage-history.csv, a fall
with resets_at unmoved; the owner's own count wins, known_left) and spends one more
window of EXHAUSTED points per slot it uses, the last ending at the natural
reset. With none to use now but the allowance renewing before the natural reset
(renewal_aim), the meter is paced to be full when it renews: he can reset it then. Under the staircase "no more than EXHAUSTED before the next slot frees"
it takes the taut string (the lowest top rate), uses the most slots whose top
rate the memory cap can spend, and paces to the first window's fill, moved out
of the owner's predicted night: tools/awake.py learns it from the times of his own
messages (23:00-07:00 Pacific when they are too few), and a message in the last
75 minutes says he is up now. Unless the meter is due full before his bedtime
(the plan's fill, or when rushing the fill a flat-out burn reaches, since a meter
full while he is awake ends in a reset he is up to press), the burn is capped (overnight_cap) so that the bridge alone (less the burn's own
cloud batches, which stop with it), at 1.5 times its
rate, could not take the meter past EXHAUSTED before he wakes: nothing locks
him out asleep. At RUSH_SPENT with a slot free it wakes the room once (held
until he is up) so he resets. The rates and the bridge's spend are in weekly
points. --rush is flat out.

The queue is backlog(): every un-annotated puzzle, those without all their
answers included (the burn solves them cold, then annotates them), and every
puzzle held as its clues alone (tools/clues_only.py), whose solve derives its
grid in tools/apply_solution.py as the nightly's does. Those rank by the same
rules as an index row: clues_only_rows() gives them one. Its order
is head_of_queue()'s: the puzzles a lockout cut off first, the hand requests,
then the redo puzzles (redo_first: hinted, with a live row on the shape
re-annotation list; owner 12-04: "Can you prioritize them?", which wins over
the 10-20 recent-first rule where they conflict),
then the newest answered puzzles of the PRIORITY_SERIES (priority_ids: the
series that bring the site's search traffic, each with its own window of newest
puzzles; the nightly's picker reads the same list),
then the series to finish off (finish_off_series: under FINISH_OFF unhinted
puzzles left, fewest left first; owner 10-22: "Can we finish off series who has
less than 200 unhinted puzzles first?"),
then the recent tier (recent_first: never annotated puzzles dated within a year
of today, newest first; owner 10-20: "puzzles newer than a year should go
first"), then the partly hinted ones (some clues hinted, some not; fewest clues missing
first; owner 10-15: "Partly hinted puzzles should be first"), then the nearly-done and small series' puzzles (small_series: those at least
NEARLY_DONE hinted whatever their size, then those under SMALL_SERIES known,
then filed; each tier fewest left to hint first, so a set completes soonest),
then the puzzles /showcase/ would pick
once annotated (showcase.wanted), then
each series' first puzzle (series.is_first_issue), then each series'
OLDEST_PER_SERIES oldest puzzles, oldest first, then the puzzles with a notable
tag (tools/puzzle_tags.py), then the indicator cover (tools/indicator_cover.py),
then the rest round-robin across the series, newest first inside each one.
Answered first (owner 10-21: "Should we do the ones with solutions first"): one
stable partition of all those pins, after the lockout cut-offs and hand
requests, which stay at the very front. The puzzles with every answer keep
their order; the cold solves and clues-only ones (cold solves fail about 86%)
leave the head and go behind the whole queue. The round-robin rest gets the
same partition: the final queue is the lockout cut-offs and hand requests, then
every answered puzzle (pins, the indicator cover, then the round-robin rest),
then every cold or clues-only one (the formerly pinned in pin order, then the
rest in round-robin order). The cover never reorders that tail.

    tools/prereset_plan.py [--may-pause] --width [CURRENT]  # runs to keep in flight here, and those the quota allows anywhere (widths)
    tools/prereset_plan.py --why  # the cap that set the last width, in words
    tools/prereset_plan.py --deadline EPOCH  # it as "Wed 04:00"
    tools/prereset_plan.py --backlog "ANNOTATE_BLOCKED" "SOLVE_BLOCKED"  # the queue
    tools/prereset_plan.py --unsolved ID      # exit 0 when ID lacks any answer
    ids | tools/prereset_plan.py --cold-held-many   # those of the ids the burn starts no cold solve of now (cold_hold)
    tools/prereset_plan.py --media-held ID    # exit 0 when ID's filing needs the media disk's blog posts and it is missing
    ids | tools/prereset_plan.py --cover-first "PINNED"   # the queue, cover first
    tools/prereset_plan.py --nightly-pick annotate MAX BLOCKED KEYED  # the nightly's queue (nightly_annotate)
    tools/prereset_plan.py --nightly-pick solve MAX BLOCKED  # the nightly's cold solves (nightly_solve)
    tools/prereset_plan.py --rush [MINUTES]   # burn flat out until the weekly meter hits 100% or its reset (MINUTES is optional, unused)
    tools/prereset_plan.py --weekly           # pace the weekly meter, a window per manual reset (the default)
    tools/prereset_plan.py --refresh-bridge-mean [HOME]  # measure the bridge over 7 days into HOME/.prereset.bridge_mean
    tools/prereset_plan.py --resets           # the manual resets free before the natural one, the plan, and his nights
    tools/prereset_plan.py --resets-left N    # the owner's own count of manual resets left (his word beats the log)
    tools/prereset_plan.py --natural-only [UNTIL_EPOCH]  # plan no manual resets until then (default: the natural reset)
    tools/prereset_plan.py --self-test
"""
import bisect
import contextlib
import datetime as dt
import hashlib
import itertools
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import NamedTuple

import awake
import batch_hold
import check_slot
import footprint
import mem_gate
import mem_pressure
import provenance
import series
import token_prices
import wake_room
import weekly_usage

REPO = Path(__file__).resolve().parent.parent

# Running wider than a need only spends its window early, which locks the
# account out until that window's reset, so the needs set the width. Each aims
# at its reset itself, rounded rather than rounded up: re-read at every
# checkpoint, a need corrects for the per-run rate's interval-to-interval noise
# as the reset nears. A reset the meter puts in the past means the window has
# turned over since it was read: the whole of a fresh one is left to spend.
WINDOW_HOURS = 7 * 24.0
# The level the paced meter's need aims at: prereset_backfill.sh stops at it on
# the weekly meter, and exports its own value.
EXHAUSTED = float(os.environ.get("EXHAUSTED") or 99)
# The need aims at the reset itself (owner 2026-10-01: "finish much closer to
# the hour in case I need some"; 10-16: "the burn should aim for being done
# right at the time not so early"). A margin before the reset spent the window
# early; what it guarded is feasibility, which the width already answers: when
# the machine is short width_for runs at the cap from now, and the need keeps
# rising as the hours shrink. Only AIM_MIN_H is kept, so the last checkpoint
# never divides by ~0.
AIM_MIN_H = 0.05
# The bridge's spend until the reset is projected at its mean rate.
# The width when neither the meter nor the last logged width can be read.
DEFAULT_WIDTH = 14
# The ceiling when memory cannot be read: ~7 GB of runs.
DEFAULT_CEILING = 28

# Memory kept free for the bridge and Docker, which share this box, and the size
# of one run when none of the burn's runs is in flight to measure. Measured
# 11-04 over 19 runs sampled every 3 s: the session plus its annotate_check
# averaged 251 MB (session 207, peak of a run 387 on average). Headroom 4 -> 2 GB on
# 11-14 at #household's word: the VM runs swappiness 0 with a 256 MB kernel reserve,
# and at ~11.4 GB used it swapped 0.11 MB/min in, 0 out. Width never drops below the
# runs alive (they are counted, never killed), which is the hysteresis.
# 12-03 owner: "No need to keep a reserve just go for it or swap": no headroom, and free swap
# counts as room (8 GB swap on the VM).
MEM_HEADROOM_KB = 0
# 12-03 (burn-memory): that 250 was VmRSS, which counts the ~95 MB of the 384 MB claude binary
# every run maps and shares (file pages, already in the page cache MemAvailable counts). What a run
# adds is its anonymous memory: 13 live runs, tree RssAnon mean 129 MB (claude alone 106-124, a run
# with annotate_check/validator children up 178-236) against a VmRSS mean of 225 and a PSS of 131.
# 160 MB = the 129 mean plus ~25% for the helper peaks and a run's growth.
RUN_RSS_KB = 230 * 1024  # 12-03: 210-240 MB RSS a claude -p run
# The least a run is taken to hold: runs a few seconds old read ~7 MB each, and
# averaging those 11-12 put the memory cap at 348 against a real ~16 (runs settle at 210-250 MB).
RUN_RSS_FLOOR_KB = RUN_RSS_KB  # 11-11 19:11: 200 MB still let 3 young runs read 13 against a real 3

# The CPU the burn may have is the cores everything else leaves idle. The burn
# is the process tree under prereset_backfill.sh, its claude runs at nice 19;
# its CPU is that tree's utime+stime+cutime+cstime, so runs that have exited
# and been reaped still count. Everything else /proc/stat calls busy is other
# load. Measured since the planner's previous call when that is CPU_SPAN_S old
# at most (one pool checkpoint is 300s), else over CPU_SAMPLE_S now.
CPU_SPAN_S = (10, 900)
CPU_SAMPLE_S = 2.0
CPU_STATE = ".prereset.cpu"
PRESSURE_STATE = ".prereset.pressure"  # mem_pressure.py: the cap held while memory thrashes
# `--rush` (owner 10-26 "burn your whole quota quickly and I can reset
# you", then "fit another seven day reset in before the Wednesday reset"): RUSH
# holds the weekly meter's reset epoch at arming. While it is armed and the
# weekly meter is under RUSH_TARGET the need is the memory cap (flat out, no cpu
# cap: burn runs are API-bound, about 0.1 core each; only a truly high load
# shrinks the pool, via load_cap). After the owner resets (the meter falls under
# RUSH_TARGET) it resumes flat out with nobody re-arming it. It disarms
# (width() deletes the file) only when the weekly reaches RUSH_TARGET or the
# weekly reset passes. The weekly meter reaching RUSH_SPENT wakes our room once
# per window (RUSH_SPENT_STAMP, cleared when the meter falls) so the owner can reset.
# Since 11-03 width() sets both switches itself (auto_rush, owner: "spend any
# resets we have so rush when we have one and don't when we don't"): a manual
# reset free arms RUSH, none free writes NATURAL_ONLY to the natural reset.
# While the owner is away (/data/owner-away.json, owner_away) he cannot press a reset, so
# none is rushed for or planned: the burn paces to the natural reset as if none were free.
RUSH = ".prereset.rush"
NATURAL_ONLY = ".prereset.natural_until"  # epoch: until then plan no manual resets
RUSH_TARGET = 100.0
RUSH_SPENT = 99.0
RUSH_SPENT_STAMP = ".prereset.rush-spent-{}"
RUSH_ROOM = "cryptic-crosswords"
# The manual resets (owner 11-01: "Are we burning at the right rate now to make
# me use all my resets? Did you take into account the natural reset I get
# too?"). The owner may reset the weekly meter MANUAL_RESETS times in each fixed window of
# RESET_SPAN_S, the whole allowance coming back at once as a window starts; a manual reset empties it but leaves the natural reset where it
# is. reset_plan paces the meter to EXHAUSTED once per reset free before the
# natural one, the last window ending at it, and RUSH_SPENT wakes our room
# then. No wake while he is asleep (tools/awake.py): fills aim outside his
# nights, and a meter full at night waits for the morning. PLAN_SHARE of the memory cap is the
# width counted on when choosing how many resets the machine can fill.
MANUAL_RESETS = 30  # 15 until 11-12, 25 until 12-02 (the reset screen: "24 of 30 left in the current 30-day window")
RESET_SPAN_S = 30 * 86400
RESET_RENEWS = 1797969600  # one window's start, 22 Dec 2026 14:00 ABT; the others are whole RESET_SPAN_S away (renewal)
MANUAL_DROP = 20.0
NATURAL_SLACK_S = 3600  # a drop this near resets_at is the natural reset
PLAN_SHARE = 0.8
# Manual resets kept back: never rushed into, never planned on. History: 11-03 17:30 kept the
# last of 15 ("we don't want to need one"); 11-04 spent them all ("In general I want them all
# burned when they are available and I'm awake to do it"). Owner 11-08: "Let's always aim to
# have one reset available. So only burn if there are two or more." So one is always held: the
# burn rushes the meter (and wakes the room to reset) only with two or more free, and with one
# or none it paces the meter to the natural reset, the held one left for him to use by hand.
MANUAL_RESERVE = 1
# Owner 12-20: "I do want to use all my resets". The count starts afresh on 22 Dec at
# 14:00 ABT, so one held past then is lost: none is held in this span (epochs).
SPEND_ALL = (1797768000, RESET_RENEWS)
# Owner 11-18: "Careful with spend you're overshooting". Rushing within a day of the
# natural reset just spends a manual reset for a few hours of quota, so pace instead.
RUSH_MIN_H = 24
PACIFIC = awake.PACIFIC
# Lockout safety (owner 11-01: "try to know when I'm awake so you don't lock me
# out when I'm sleeping"). Unless the plan fills the meter before his next
# night (tools/awake.py), the burn is capped so that, were it to stop, the
# bridge alone at NIGHT_BRIDGE_FACTOR times its measured rate would leave the
# meter NIGHT_GUARD points under EXHAUSTED when he wakes (or at the reset, if
# sooner): overnight_cap. "The bridge" there is what goes on with the burn
# stopped (standing): the measured bridge rate holds the burn's cloud batches
# too, and no more are sent at a cap of 0. Charged as unavoidable until morning
# they throttled the burn on its own spend (12-25: 160 puzzles back from the
# cloud in an hour read the bridge at 3.3 pts/h, 1.0 of it theirs, and the cap
# fell from 7 to 0). What the batches already out have yet to spend
# (cloud_burn.owed) is charged once, on the meter.
NIGHT_BRIDGE_FACTOR = 1.5
NIGHT_GUARD = 1.0

# The bridge's spend until the reset is its rate over the last SPEND_WINDOW_S:
# the weekly meter's rise in usage-history.csv, split between the burn and
# everything else by the tokens their transcripts record in the same span.
# A token is weighted by its list price (token_prices.weight: the dollars of the message's
# usage, an unknown model costing as its family's current one). The burn's own turns are
# the records whose cwd is this tree.
# That split is only the fallback. The meter also counts spend no transcript here
# shows, and splitting the whole rise between the transcripts that are here
# gave that spend to the burn (2026-12-09: others really 3-8 points an hour,
# read as 0.8; a run read at 2.2 points an hour, really about 0.6), so the pace asked
# for 4-6 runs where it needed about 15 and the window turned over at 77%. fit_spend
# takes the unseen spend apart from the seen by how the meter moved over the week as all
# the tokens on record rose and fell, the burn's, the bridge's and the cloud batches'
# (cloud_burn.spend, from the usage each batch reports): the points per token are the
# slope, one for all of them since a weight is a price, and the unseen spend the intercept.
# A run at home costs its own tokens at that slope; everybody else's spend, the cloud's
# with it, is the rest of the rise, so the two always add up to the meter.
# The slope is not taken over the burn's tokens alone: the cloud lane works when the burn
# does, so its spend read as the burn's (2026-12-25: 688M of cloud weight beside the burn's
# 95M put a run at 1.35 points an hour, really about 0.2, and the night's cap at 1 run).
# Six hours, not one: a one-hour window read a short spike (18-27 points an
# hour) as the rate for the whole rest of the window, so the pacer found the
# bridge alone would reach 99%, gave the burn 0, and the quota went unspent
# (owner 2026-10-17: "Why aren't we burning").
SPEND_WINDOW_S = 6 * 3600
# But the 6-hour rate is only for the short term (the night guard, the machine's
# capacity). paced_need projects the bridge to the reset, a week out, and the
# rooms' morning peak (1.4-3 pts/h) is not their mean: multiplied by 140 hours
# it exceeded all that was left and the burn ran at width 0 for a morning
# (2026-11-05) with 31k puzzles queued. The projection uses the bridge's rate over
# the last BRIDGE_MEAN_WINDOW_S instead. Reading a week of transcripts takes minutes,
# so bridge_mean keeps the value in BRIDGE_MEAN_FILE for BRIDGE_MEAN_TTL_S, and
# refreshes it in a detached process (--refresh-bridge-mean); until the first
# refresh lands, the short rate stands.
BRIDGE_MEAN_WINDOW_S = 7 * 24 * 3600
BRIDGE_MEAN_TTL_S = 24 * 3600
BRIDGE_MEAN_RETRY_S = 1800
BRIDGE_MEAN_FILE = ".prereset.bridge_mean"
# The bridge samples the meter every 5 minutes, with gaps of up to hours. Past this age the
# last six hours cannot be measured: the week's mean on file stands for both rates
# (bridge_spend). 12-21: a gap read as 0.5 pts/h to the reset and none overnight, so the
# width jumped as samples stopped and came back, and nothing was kept for his night.
METER_STALE_S = 900
# Everybody else's points an hour with no sample and no mean ever measured: the highest
# weekly mean on record (12-09).
OTHER_USE_DEFAULT = 5.0
# The burn's per-run rate from the transcripts needs this many run-hours in
# the window, else the log's rate below stands.
RUN_HOURS_MIN = 0.25

# Weekly points one run in flight spends per hour. Measured off the burn's own
# meter lines in .prereset.log (see per_run_rate); this is the fallback when
# too few are readable.
PER_RUN_RATE = 0.3
# The meter line after_wave logs at every pool checkpoint:
#   weekly 33% -> 34% in 0.083h at width 12.40 (pool of 14)
# where the width is the runs in flight on average over the interval, measured.
METER_LINE = re.compile(r"weekly (\d+)% -> (\d+)% in ([\d.]+)h at width (\d+(?:\.\d+)?)")
# Newer lines say the pool asked for and when the interval ended, which slot_weight
# needs to count the tokens spent in it: "... (pool of 14, ended 1796812345)".
SLOT_LINE = re.compile(METER_LINE.pattern + r" \(pool of (\d+), ended (\d+)\)")
# The meter is in whole points sampled every few minutes: fit_spend reads its rise
# over stretches at least this long.
FIT_SPAN_S = 3600
# The width the burn last ran at: "--- pool of 14: ..." at every checkpoint.
WIDTH_LINE = re.compile(r"^--- pool of (\d+):")
RATE_LINES = 60
RATE_MIN_LINES = 10
# Runs in flight on average under which an interval says nothing about a run's rate.
MIN_RATE_WIDTH = 1.0
# 10-28 undershoot: the transcript split found 1.13 run-hours where the runs
# flew far longer, so it read a per-run rate 3x the meter lines'; the need came
# out 1. The transcript rate may be at most RATE_CAP_FACTOR times the log's
# rate, and width-1 intervals count.
RATE_CAP_FACTOR = 1.0
# What a fit on file must have been made with to be read: these prices, and every token on record.
FIT_STAMP = f"{token_prices.STAMP} all tokens"


def ceiling(rushing=False):
    """The level the weekly need aims at and must stay under."""
    return RUSH_TARGET if rushing else EXHAUSTED


def rush_active(stamp, week_pct, now=None):
    """True while a rush is armed (RUSH holds the weekly reset epoch it ends
    at, still ahead) and the weekly meter is under RUSH_TARGET."""
    try:
        until = float(stamp)
    except (TypeError, ValueError):
        return False
    if until <= (time.time() if now is None else now):
        return False
    return week_pct is not None and week_pct < RUSH_TARGET


def rush_disarmed(stamp, week_pct, now):
    """True when an armed rush is over for good: the weekly meter is spent or
    its reset has passed. An unreadable stamp or meter keeps it."""
    try:
        return float(stamp) <= now or (week_pct is not None and week_pct >= RUSH_TARGET)
    except (TypeError, ValueError):
        return False


def rush_notify(home, name, pct, say, now=None, due=True, text=None, sleep=None):
    """Wake our room once per window when meter `name` reaches RUSH_SPENT and
    a reset is `due`; when it falls, the stamp goes with one all-clear wake, so
    the next window wakes it again. While the owner is asleep (`sleep`, tools/awake.py) the wake waits (no
    stamp) for the morning."""
    mark = home / RUSH_SPENT_STAMP.format(name)
    if pct is None:
        return False
    if pct < RUSH_SPENT:
        # The room still holds the spent-meter wake as if it stood: once the
        # meter falls (a manual reset), say so once, or it repeats a stale
        # "nearly used up" to the owner.
        if mark.exists():
            mark.unlink(missing_ok=True)
            say(f"The {name} meter is back down to {pct:g}%: the earlier warning that the rush "
                "had spent it no longer holds, and the burn carries on.")
            return True
        return False
    if not due or mark.exists() or quiet(time.time() if now is None else now, sleep):
        return False
    try:
        mark.write_text(f"{pct:g}\n")
    except OSError:
        return False
    say(text or f"The rush has spent the {name} meter ({pct:g}%): reset it to carry on. "
        f"The burn resumes by itself once it falls.")
    return True


def rush_wake(text):
    wake_room.wake(text, RUSH_ROOM, silent=True)


def per_run_rate(lines, last=RATE_LINES, least=RATE_MIN_LINES, min_width=MIN_RATE_WIDTH):
    """Weekly points per run-hour over the last `last` meter lines logged,
    PER_RUN_RATE under `least` usable ones. An interval whose meter fell crossed
    a reset and says nothing, so it is skipped, as is one with under `min_width`
    runs in flight on average: the rooms' own spend over almost no runs reads as
    an enormous per-run rate (10-23: 38% -> 79% in 3.55h at width 0.01 = 1,150 a
    run-hour, which held the need at 0 for hours with 41,864 puzzles queued)."""
    points = run_hours = 0.0
    meters = [m for m in map(METER_LINE.search, lines) if m][-last:]
    used = 0
    for m in meters:
        before, after, hours, width = int(m[1]), int(m[2]), float(m[3]), float(m[4])
        if after < before or hours <= 0 or width < min_width:
            continue
        points += after - before
        run_hours += hours * width
        used += 1
    if used < least or points <= 0:
        return PER_RUN_RATE
    return points / run_hours


def capped_rate(measured, log_rate):
    """The transcript-split burn rate, held to RATE_CAP_FACTOR times the meter
    lines' rate; the log's rate when there is no transcript one."""
    if not measured:
        return log_rate
    return min(measured, log_rate * RATE_CAP_FACTOR)


def paced_need(pct, hours_left, rate, bridge_rate):
    """Runs that would spend, by the weekly reset, what the meter has left up
    to EXHAUSTED after the bridge's projected spend, 0 when the bridge alone
    spends it. pct and hours_left are the weekly meter's; rate (per run-hour)
    and bridge_rate (an hour) are weekly points. A reset already passed is a
    fresh week, all of it left. The spend is due at the reset (aim_hours); the
    bridge's is projected to the reset at its mean; a need over the machine's
    caps is returned as is, width_for caps it. None when any input is missing
    or unusable."""
    try:
        if pct is not None and hours_left <= 0:
            pct, hours_left = 0, WINDOW_HOURS
        if rate <= 0:
            return None
        hours = aim_hours(hours_left)
        bridge = max(0.0, bridge_rate or 0.0) * max(hours, hours_left)
        left = (EXHAUSTED - pct) - bridge
        return max(0, round(left / (hours * rate)))
    except (TypeError, ValueError, ZeroDivisionError, OverflowError):
        return None


def aim_hours(hours_left):
    """Hours until the need's deadline: the reset itself, at least AIM_MIN_H
    so the last checkpoint does not divide by ~0."""
    return max(AIM_MIN_H, hours_left)


def manual_resets(csv_text, since=0.0):
    """Epochs of the manual resets in usage-history.csv at or after `since`:
    a weekly drop of over MANUAL_DROP points unless it lands within
    NATURAL_SLACK_S of the previous row's resets_at (that is the natural reset;
    a manual one can move resets_at too, so the move is no tell)."""
    rows = []
    for line in (csv_text or "").splitlines():
        f = line.split(",")
        try:
            if len(f) >= 4 and f[1] == "seven_day":
                rows.append((float(f[0]), float(f[2]), float(f[3])))
        except ValueError:
            continue
    rows.sort()
    return [b[0] for a, b in itertools.pairwise(rows)
            if b[0] >= since and a[1] - b[1] > MANUAL_DROP
            and abs(b[0] - a[2]) > NATURAL_SLACK_S]


def renewal(now):
    """The epoch the manual-reset allowance next renews, after `now`."""
    return RESET_RENEWS + (math.floor((now - RESET_RENEWS) / RESET_SPAN_S) + 1) * RESET_SPAN_S


def used_resets(now):
    """Epochs of the manual resets logged since the allowance last renewed."""
    return manual_resets(_read(weekly_usage.SAMPLE_CSV_PATH), renewal(now) - RESET_SPAN_S)


def reset_slots(resets, now, allowed=MANUAL_RESETS):
    """When each manual reset the owner may still use is free: `now` for each of the
    `allowed` that `resets` (used_resets) leaves. The next window's are renewal_aim's."""
    return [now] * max(0, allowed - len(resets))


def known_left(text, used, now):
    """The owner-stated cap on manual resets left (the usage API shows no count and
    the log misses resets, so his word wins): his N less the resets detected after
    his word, until the allowance renews. None with no usable anchor."""
    try:
        note = json.loads(text)
        left, at = int(note["left"]), float(note["at"])
    except (TypeError, ValueError, KeyError, AttributeError):
        return None
    if not renewal(now) - RESET_SPAN_S <= at <= now + 60:
        return None
    return max(0, left - sum(1 for t in used if t > at))


def anchor_path():
    """The owner's reset count, shared with the bridge: JSON {"left": N, "at": epoch}."""
    return Path(os.environ.get("RESET_ANCHOR", "/data/reset-anchor.json"))


def away_path():
    """The household-wide owner-away record: JSON {"until": epoch, "why": "..."}."""
    return Path(os.environ.get("OWNER_AWAY", "/data/owner-away.json"))


def owner_away(now):
    """The epoch the owner is away until, or None when he is home (the record
    missing, unreadable, or its `until` past). Only he can press a manual reset, so
    while he is away none is planned or rushed for: every rush and reset-plan
    decision reads this one answer."""
    try:
        until = float(json.loads(_read(away_path()) or "")["until"])
    except (TypeError, ValueError, KeyError):
        return None
    return until if until > now else None


def no_manual_resets(home, now):
    """True while no manual reset may be planned: NATURAL_ONLY is ahead or the owner is away."""
    return natural_only(_read(home / NATURAL_ONLY), now) or owner_away(now) is not None


def anchor_self_test():
    import tempfile
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        old = os.environ.get("RESET_ANCHOR")
        os.environ["RESET_ANCHOR"] = str(Path(tmp) / "anchor.json")
        try:
            now = RESET_RENEWS - 86400.0
            if known_left(_read(anchor_path()), [], now) is not None:
                print("FAIL a missing anchor file gave a count", file=sys.stderr)
                bad += 1
            anchor_path().write_text(json.dumps({"left": 2, "at": now - 100}))
            if known_left(_read(anchor_path()), [now - 50], now) != 1:
                print("FAIL the shared anchor is not read (2 left, 1 used since)", file=sys.stderr)
                bad += 1
            anchor_path().write_text("junk")
            if known_left(_read(anchor_path()), [], now) is not None:
                print("FAIL an unparseable anchor gave a count", file=sys.stderr)
                bad += 1
        finally:
            if old is None:
                os.environ.pop("RESET_ANCHOR")
            else:
                os.environ["RESET_ANCHOR"] = old
    return bad


def away_self_test():
    import tempfile
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        old = os.environ.get("OWNER_AWAY")
        os.environ["OWNER_AWAY"] = str(Path(tmp) / "away.json")
        home = Path(tmp)
        now = 1_000_000.0
        until = now + 4 * 86400
        try:
            def fail(what):
                nonlocal bad
                print(f"FAIL {what}", file=sys.stderr)
                bad += 1
            if owner_away(now) is not None or no_manual_resets(home, now):
                fail("a missing away file read as away")
            away_path().write_text(json.dumps({"until": now + 86400, "why": "cruise"}))
            if owner_away(now) != now + 86400 or not no_manual_resets(home, now):
                fail("an active away record was not read")
            rush, words = rush_choice(10, until, now, owner_away(now))
            if rush or "owner away until" not in words or "no manual resets planned" not in words:
                fail(f"rush_choice while away = {rush!r} {words!r} (want pacing, away words)")
            if not rush_choice(10, until, now)[0]:
                fail("rush_choice at home with 10 free did not rush")
            (home / RUSH).write_text("1\n")
            auto_rush(home, 10, until, now, owner_away(now))
            if (home / RUSH).exists() or not natural_only(_read(home / NATURAL_ONLY), now):
                fail("auto_rush while away left RUSH armed or NATURAL_ONLY unwritten")
            (home / NATURAL_ONLY).unlink()
            away_path().write_text(json.dumps({"until": now - 1, "why": "cruise"}))
            if owner_away(now) is not None or no_manual_resets(home, now):
                fail("an expired away record still read as away")
            auto_rush(home, 10, until, now, owner_away(now))
            if not (home / RUSH).exists() or (home / NATURAL_ONLY).exists():
                fail("auto_rush with the away record expired did not rush")
            away_path().write_text("junk")
            if owner_away(now) is not None:
                fail("an unparseable away record read as away")
        finally:
            if old is None:
                os.environ.pop("OWNER_AWAY")
            else:
                os.environ["OWNER_AWAY"] = old
    return bad


def capped_slots(slots, anchor):
    """`slots` (reset_slots) limited to the owner-stated `anchor` (known_left), if any."""
    return slots if anchor is None else list(slots[:anchor])


def reserve_at(now):
    """The manual resets held back at `now`: MANUAL_RESERVE, none during SPEND_ALL."""
    return 0 if SPEND_ALL[0] <= now < SPEND_ALL[1] else MANUAL_RESERVE


def spendable(slots, reserve=None):
    """The slots the burn may plan on: all but the last `reserve` (reserve_at), which stay
    the owner's (11-08: "always aim to have one reset available")."""
    keep = MANUAL_RESERVE if reserve is None else reserve
    return list(slots[:max(0, len(slots) - keep)])


def steepest(start, done, total, corners, until):
    """The fastest rate (points an hour) a schedule must reach to spend
    `total` by `until`, having spent `done` at `start` and at most U by each
    corner (t, U) still ahead: the last leg of the taut string."""
    legs = [(start, done)] + [(t, u) for t, u in corners if start < t < until]
    return max((total - u) / max(AIM_MIN_H, (until - t) / 3600) for t, u in legs)


def reset_due(plan, slots, now):
    """True when the plan uses a manual reset, one is free now, and the meter
    is due full now: the moment to wake the owner to reset."""
    return bool(plan and plan[0] and slots and slots[0] <= now and plan[1] <= now + 600)


def quiet(epoch, sleep=None):
    """True when the owner is predicted asleep at `epoch` (tools/awake.py; None:
    the fixed 23:00-07:00 Pacific)."""
    return awake.asleep(epoch, sleep)


def overnight_cap(pct, now, end, rate, bridge, bed=None):
    """The most runs that, spread until `end` (his predicted wake, or the reset
    if sooner), leave room for the bridge alone at NIGHT_BRIDGE_FACTOR times
    `bridge` to stay NIGHT_GUARD points under EXHAUSTED until then. Before `bed`
    (his bedtime; None: now) the bridge counts at its plain rate: he is awake, and
    the burn re-plans every checkpoint, so the margin is for the hours nobody
    watches. 11-17: charging 1.5x over all 15h to a 03:00 reset at noon read
    24% + 3.6 x 1.5 x 15.3 = 107% and capped the burn at 0, where the bridge's
    real spend left ~20 points. None when an input is missing."""
    try:
        hours = max(AIM_MIN_H, (end - now) / 3600)
        day = 0.0 if bed is None else min(hours, max(0.0, (bed - now) / 3600))
        spend = max(0.0, bridge or 0.0) * (day + NIGHT_BRIDGE_FACTOR * (hours - day))
        room = EXHAUSTED - NIGHT_GUARD - pct - spend
        return max(0, int(room / (hours * rate)))
    except (TypeError, ValueError, ZeroDivisionError, OverflowError):
        return None


def abt(epoch):
    """`epoch` as the owner reads times: Alberta, to the nearest minute, "Wed 04:00 ABT"."""
    from zoneinfo import ZoneInfo
    t = dt.datetime.fromtimestamp(round(epoch / 60) * 60, ZoneInfo("America/Edmonton"))
    return f"{t:%a %H:%M} ABT"


def renewal_aim(now, until, sleep=None, away=None):
    """The epoch the meter should be full when no manual reset can be used now but
    the allowance renews before the natural reset `until` and brings one he may use
    (reserve_at): the renewal, or his waking when he is predicted asleep then. None
    when neither comes before `until`, or while he is `away` (owner_away). 12-21: with
    none left and the renewal 15 h before the natural reset, pacing to the natural one
    set aside 35 h of the other rooms' spend, not 20, and the burn stood idle."""
    at = renewal(now)
    if away is not None or MANUAL_RESETS <= reserve_at(at):
        return None
    if quiet(at, sleep):
        at = awake.next_sleep(at, sleep)[1]
    return at if at < until else None


def renewal_plan(pct, now, at):
    """reset_plan's answer for a meter due full at `at` (renewal_aim): the one reset he can use then."""
    return 1, at, max(0.0, EXHAUSTED - pct) / max(AIM_MIN_H, (at - now) / 3600)


def rush_choice(left, until, now, away=None, renews=None):
    """(rush, words) for `left` manual resets free now and the natural reset at
    `until` (owner 11-03: "spend any resets we have so rush when we have one and
    don't when we don't"), the last MANUAL_RESERVE kept unspent (11-08: rush only with two or
    more free). Words are the status line's: "rushing; 2 of 25 manual resets left" or
    "pacing to Wed 04:00 ABT reset; 1 of 25 manual resets left; 1 kept in reserve". With
    `renews` (renewal_aim) the pace is to that, not to the natural reset."""
    tally = f"{left} of {MANUAL_RESETS} manual resets left"
    if away is not None:
        return False, (f"pacing to {abt(until)} reset; owner away until {abt(away)}, "
                       f"no manual resets planned")
    goal = f"{abt(until)} reset" if renews is None else f"{abt(renews)} as the manual resets renew"
    if until - now < RUSH_MIN_H * 3600:
        return False, f"pacing to {goal}; {tally}; natural reset near"
    reserve = reserve_at(now)
    if left > reserve:
        return True, f"rushing; {tally}"
    held = f"; {min(left, reserve)} kept in reserve" if left and reserve else ""
    return False, f"pacing to {goal}; {tally}{held}"


def auto_rush(home, left, until, now, away=None, renews=None):
    """Arm or disarm the rush from the manual resets free: more than
    MANUAL_RESERVE free arms RUSH (to the natural reset) and clears
    NATURAL_ONLY, so the meter is spent and the room woken to reset; no more
    free removes RUSH and writes NATURAL_ONLY to
    the natural reset, so the burn paces the meter to EXHAUSTED by then. The
    files stay the burn's switches (--rush, --natural-only), now set from the
    count each call instead of by hand. Returns rush_choice's words."""
    rush, words = rush_choice(left, until, now, away, renews)
    try:
        if rush:
            if not rush_active(_read(home / RUSH), 0.0, now):
                (home / RUSH).write_text(f"{until:.0f}\n")
            (home / NATURAL_ONLY).unlink(missing_ok=True)
        else:
            (home / RUSH).unlink(missing_ok=True)
            if not natural_only(_read(home / NATURAL_ONLY), now):
                (home / NATURAL_ONLY).write_text(f"{until:.0f}\n")
    except OSError as exc:
        print(f"width: rush switch not written: {exc}", file=sys.stderr)
    return words


def natural_only(text, now):
    """True while the NATURAL_ONLY file's epoch (`text`) is still ahead."""
    try:
        return now < float(text)
    except (TypeError, ValueError):
        return False


def standing(bridge, cloud):
    """The part of `bridge` (points an hour) that goes on with the burn stopped: less
    the cloud batches' `cloud` inside it. All of it when theirs is unknown."""
    return bridge if bridge is None or cloud is None else max(0.0, bridge - cloud)


def night_guard(pct, now, hours_left, plan, rate, bridge, sleep, natural=False, reach=None, cloud=None,
                owed=0.0):
    """(overnight_cap's runs, the epoch it guards to) unless the meter is due
    full (the plan's fill, else the reset) by the owner's next bedtime; None then
    or when the meter is unread. `natural`: the target is the natural reset,
    which needs no owner, so nothing holds the meter back for his sleep.
    `reach`: the points an hour a flat-out burn spends (rushing); the meter then
    fills when it can, not when the plan paces it, and a fill before his bedtime
    ends in a reset he is awake to press, so the hours up to it need no cap.
    `cloud` and `owed` are bridge_spend's: the cap leaves room for standing(bridge,
    cloud) an hour and `owed` points once."""
    if natural or pct is None or hours_left is None or hours_left <= 0 or not rate:
        return None
    until = now + hours_left * 3600
    bed, up = awake.next_sleep(now, sleep)
    fill = plan[1] if plan and plan[0] else until
    if reach and reach > 0:
        fill = min(fill, now + max(0.0, EXHAUSTED - pct) / reach * 3600)
    if fill <= bed:
        return None
    end = min(up, until)
    runs = overnight_cap(pct + owed, now, end, rate, standing(bridge, cloud), bed)
    return None if runs is None else (runs, end)


def reset_plan(pct, now, until, slots, cap_rate=None, sleep=None):
    """(resets used, epoch the meter should reach EXHAUSTED, rate points an
    hour) for a weekly meter at `pct` with manual resets free at `slots`
    before the natural reset `until`. Each reset buys one more window of
    EXHAUSTED points; the meter can spend at most to EXHAUSTED before the next
    slot frees, so the schedule is the taut string under that staircase. It
    uses the most slots (earliest first) whose steepest leg the machine's
    cap_rate holds (None: no cap). With none used the fill is the natural reset.
    A fill in the owner's predicted night (`sleep`, tools/awake.py) moves to its
    nearer edge the rates allow (his bedtime only while the cap holds it), so
    he is awake to reset."""
    head = max(0.0, EXHAUSTED - pct)
    hours = max(AIM_MIN_H, (until - now) / 3600)
    for k in range(len(slots), -1, -1):
        corners = [(t, head + EXHAUSTED * i) for i, t in enumerate(slots[:k])]
        total = head + EXHAUSTED * k
        top = steepest(now, 0.0, total, corners, until)
        if k == 0 or cap_rate is None or top <= cap_rate:
            break
    if k == 0:
        return 0, until, head / hours
    # The first leg: the shallowest line from now to a corner still ahead or the end.
    first = min([total / hours] + [u / ((t - now) / 3600) for t, u in corners if now < t < until])
    fill = now + head / first * 3600 if first > 0 else now
    if fill > now and quiet(fill, sleep):
        early, late = awake.next_sleep(fill, sleep)
        rest = [(t, u) for t, u in corners if t > late]
        ok_early = early > now and (cap_rate is None or head / ((early - now) / 3600) <= cap_rate)
        ok_late = late < until and (cap_rate is None
                                    or steepest(late, head, total, rest, until) <= cap_rate)
        if ok_early and (fill - early <= late - fill or not ok_late):
            fill = early
        elif ok_late:
            fill = late
    rate = head / max(AIM_MIN_H, (fill - now) / 3600)
    return k, fill, rate


def meter_rows(csv_text, start, end):
    """The weekly meter's samples in [start, end], (epoch, percent), in order."""
    rows = []
    for line in (csv_text or "").splitlines():
        f = line.split(",")
        try:
            if len(f) >= 3 and f[1] == "seven_day" and start <= float(f[0]) <= end:
                rows.append((float(f[0]), float(f[2])))
        except ValueError:
            continue
    return sorted(rows)


def fit_spend(rows, marks, span=FIT_SPAN_S, least=RATE_MIN_LINES):
    """(points an hour everything but the burn spends, points per token weight):
    the least-squares line through the meter's rise over stretches of at least
    `span` seconds between resets, against all the tokens on record in each. rows
    are meter_rows', marks spend_marks'. Everything else is whatever the burn's own
    tokens at that slope do not explain: the bridge's, the cloud batches' and the
    intercept, which is the spend no record here shows. None under `least`
    stretches, or when the tokens never varied enough to tell."""
    marks = sorted(marks, key=lambda m: m[2])
    when = [t for _, _, t in marks]
    total = list(itertools.accumulate((w for _, w, _ in marks), initial=0.0))
    mine = list(itertools.accumulate((w if b else 0.0 for b, w, _ in marks), initial=0.0))
    spans, begun, points, burn = [], None, 0.0, 0.0
    for (t0, p0), (t1, p1) in itertools.pairwise(rows):
        if begun is None:
            begun = t0
        if p1 < p0:  # a reset: the stretch across it says nothing
            begun, points = t1, 0.0
            continue
        points += p1 - p0
        if t1 - begun >= span:
            lo, hi = bisect.bisect_left(when, begun), bisect.bisect_left(when, t1)
            spans.append((total[hi] - total[lo], (t1 - begun) / 3600, points))
            burn += mine[hi] - mine[lo]
            begun, points = t1, 0.0
    if len(spans) < least:
        return None
    ww = sum(w * w / h for w, h, _ in spans)
    w, h, p = (sum(x[i] for x in spans) for i in range(3))
    wp = sum(x * y / z for x, z, y in spans)
    det = ww * h - w * w
    if w <= 0 or p <= 0 or det <= 1e-6 * ww * h:
        return None
    slope, unseen = (wp * h - p * w) / det, (ww * p - w * wp) / det
    if slope <= 0:
        return None
    if unseen < 0:
        slope = p / w
    return max(0.0, p - slope * burn) / h, slope


def slot_weight(lines, burn, now, hours=None, least=RATE_MIN_LINES):
    """The token weight one slot of the pool spends an hour, from the logged
    intervals that say when they ended: the burn's (epoch, weight)s inside them
    over the slots asked for. Tokens are exact where the meter is whole points, so
    a short look back is enough: no longer than the `hours` the answer must hold
    for, and at least `least` intervals. A slot is one of the POOL, the number the
    planner sets: the width logged beside it also counts finished runs waiting
    for their commit (12-09: 45 in flight, 14 running, a pool of 25). None with too
    few intervals."""
    burn = sorted(burn)
    when = [t for t, _ in burn]
    total = list(itertools.accumulate((w for _, w in burn), initial=0.0))
    tokens = slots = covered = 0.0
    used = 0
    for m in reversed([m for m in map(SLOT_LINE.search, lines) if m]):
        long, pool, end = float(m[3]), int(m[5]), float(m[6])
        if hours is not None and used >= least and covered >= hours:
            break
        if not when or end - long * 3600 < when[0]:
            break  # older than the tokens read
        if pool < 1 or long <= 0 or end > now:
            continue
        tokens += (total[bisect.bisect_left(when, end)]
                   - total[bisect.bisect_left(when, end - long * 3600)])
        slots += pool * long
        covered += long
        used += 1
    return tokens / slots if used >= least and tokens > 0 else None


def meter_rise(csv_text, start, end):
    """(points, hours) the weekly meter rose over its rows in [start, end]:
    the sum of its rises, a fall being a reset. None with under two rows, or
    when the newest is more than METER_STALE_S before end."""
    rows = meter_rows(csv_text, start, end)
    if len(rows) < 2 or end - rows[-1][0] > METER_STALE_S:
        return None
    points = sum(max(0.0, b[1] - a[1]) for a, b in itertools.pairwise(rows))
    return points, (rows[-1][0] - rows[0][0]) / 3600


TIMESTAMP = re.compile(r'"timestamp":"([^"]+)"')


def _epoch(stamp):
    try:
        return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _tail(path, start, chunk=1 << 18):
    """The lines of a transcript from about start on, one at a time: read back
    from the end a chunk at a time until a line older than start, since a
    session file is written in time order and the window is its last hour.
    Streamed: a week's window of a long session was read whole, decoded whole
    and split whole, ~1.7 GB resident for the daily bridge-mean refresh."""
    with open(path, "rb") as fh:
        size = fh.seek(0, 2)
        at = size
        while at > 0:
            at = max(0, at - chunk)
            fh.seek(at)
            head = fh.read(min(chunk, size - at)).split(b"\n", 2)
            line = head[1] if at and len(head) > 1 else head[0]
            m = TIMESTAMP.search(line.decode(errors="replace"))
            if m and (_epoch(m[1]) or 0) < start:
                break
            chunk *= 2
        fh.seek(at)
        for raw in fh:
            # str.splitlines, as this read the whole text before: it also cuts at U+2028, \x85 and
            # the like, which breaks a record holding one (dropped as unparsable). Kept as is: the
            # planner's output does not move with this change.
            yield from raw.decode(errors="replace").splitlines()


def same_tree(cwd, burn_cwd):
    """True when a record's cwd is the burn's tree. The burn runs from
    /data/home/.cryptic-teacher/prereset_backfill, which its records name
    <home>/.cryptic-teacher/prereset_backfill (the same directory), so an
    exact match never held and the burn's spend was counted as the bridge's;
    the last two path parts decide instead."""
    if not isinstance(cwd, str):
        return False
    a, b = Path(cwd).parts[-2:], Path(burn_cwd).parts[-2:]
    return cwd == burn_cwd or (len(a) == 2 and a == b)


# Directories under a project that hold no transcripts: a session's tool outputs, thousands of
# files each. `glob("**/*.jsonl")` walked them all every call (~110 MB of directory reads a
# minute, the page cache dropped under it); skipping them finds the same .jsonl files.
NO_TRANSCRIPTS = frozenset({"tool-results", "memory", "node_modules", ".git"})


def transcript_files(projects):
    """Every .jsonl under projects, the tree walked without the NO_TRANSCRIPTS directories."""
    stack = [str(projects)]
    while stack:
        try:
            with os.scandir(stack.pop()) as it:
                entries = list(it)
        except OSError:
            continue
        for e in entries:
            try:
                if e.is_dir(follow_symlinks=False):
                    if e.name not in NO_TRANSCRIPTS:
                        stack.append(e.path)
                elif e.name.endswith(".jsonl"):
                    yield Path(e.path)
            except OSError:
                continue


def transcript_spend(projects, burn_cwd, start, end):
    """(other, burn, burn run-hours) over [start, end]: transcript_marks summed."""
    marks, hours = transcript_marks(projects, burn_cwd, start, end)
    return (sum(w for b, w, _ in marks if not b), sum(w for b, w, _ in marks if b), hours)


def transcript_marks(projects, burn_cwd, start, end):
    """([(the burn's?, token weight, epoch)], burn run-hours) over [start, end]
    from every transcript under projects: one mark per message id, the burn's
    being the records whose cwd is burn_cwd; a run-hour is a burn session's first
    to last record in the span, subagents' records counting as tokens only."""
    spend, spans = {}, {}
    burn_cwd = str(burn_cwd)
    # Per-transcript records are kept between runs with the byte offset read so far, so a
    # run reads only what a session appended since (the hourly re-tail of every live
    # transcript's last chunk was ~25 MB/min). Best effort; a changed burn_cwd drops it.
    # One file a window size: the hourly spend (a one-hour window) drops every record older than its
    # start, so sharing one with the weekly bridge-mean refresh made that read the whole week from
    # scratch each day (52 CPU-s and 1.7 GB), and then be pruned to an hour by the next hourly run.
    name = "plan-transcripts-week.json" if end - start > 2 * 86400 else "plan-transcripts.json"
    cache_file = Path(os.environ.get("CT_MTIME_CACHE_DIR") or Path.home() / ".cache" / "ct-mtime") / name
    try:
        cache = json.loads(cache_file.read_text(encoding="utf-8"))
        if cache.get("burn_cwd") != burn_cwd or cache.get("prices") != token_prices.STAMP:
            cache = {}  # the records hold weights: another burn's, or at other prices, are not these
    except (OSError, ValueError, AttributeError):
        cache = {}
    cache["burn_cwd"] = burn_cwd
    cache["prices"] = token_prices.STAMP
    files = cache.setdefault("files", {})
    seen, dirty = set(), False
    for path in transcript_files(projects):
        try:
            st = path.stat()
            if st.st_mtime < start:
                continue
            key = str(path)
            ent = files.get(key)
            # A replaced file (tools/transcript_prune.py cuts images out) is another inode:
            # the offset read so far means nothing in it.
            if ent and ent.get("ino") == st.st_ino and ent["off"] <= st.st_size:
                if ent["off"] == st.st_size:
                    lines, off = [], ent["off"]
                else:
                    with open(path, "rb") as fh:
                        fh.seek(ent["off"])
                        data = fh.read(st.st_size - ent["off"])
                    cut = data.rfind(b"\n") + 1
                    lines, off = data[:cut].decode(errors="replace").splitlines(), ent["off"] + cut
                recs = ent["recs"]
            else:
                lines = _tail(path, start)
                off = st.st_size
                recs = []
        except OSError:
            continue
        seen.add(key)
        new = []
        try:
            for line in lines:
                if '"usage"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                msg = rec.get("message")
                when = _epoch(rec.get("timestamp") or "")
                if (not isinstance(msg, dict) or not isinstance(msg.get("usage"), dict)
                        or when is None):
                    continue
                new.append([when, same_tree(rec.get("cwd"), burn_cwd), msg.get("id") or rec.get("uuid"),
                            token_prices.weight(msg.get("model"), msg["usage"]), rec.get("sessionId"),
                            bool(rec.get("isSidechain"))])
        except OSError:  # the transcript went away mid-read
            continue
        if new or not ent or off != ent.get("off") or ent.get("ino") != st.st_ino:
            dirty = True
        recs = [r for r in recs + new if r[0] >= start - 3600]
        files[key] = {"off": off, "ino": st.st_ino, "recs": recs}
        for when, burn, mid, weight, sid, side in recs:
            if not start <= when <= end:
                continue
            spend[mid] = (burn, weight, when)
            if burn and not side:
                lo, hi = spans.get(sid, (when, when))
                spans[sid] = (min(lo, when), max(hi, when))
    for key in [k for k in files if k not in seen]:
        del files[key]
        dirty = True
    if dirty:
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_file.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(cache), encoding="utf-8")
            tmp.replace(cache_file)
        except OSError:
            pass
    return list(spend.values()), sum(hi - lo for lo, hi in spans.values()) / 3600


def split_rates(rise, other, burn, burn_hours):
    """(bridge points an hour, burn points per run-hour) from the meter's rise
    (points, hours) and the span's token weights: the points are split in
    proportion to the tokens. The burn's rate is None without RUN_HOURS_MIN
    run-hours to divide by; both are None without a rise to split."""
    if not rise or rise[1] <= 0:
        return None, None
    points, hours = rise
    if other + burn <= 0:
        return points / hours, None
    per_token = points / (other + burn)
    burn_rate = (per_token * burn / burn_hours
                 if burn > 0 and burn_hours >= RUN_HOURS_MIN else None)
    return per_token * other / hours, burn_rate


def _cg_num(path):
    """A cgroup file's number, None when unreadable or "max" (no limit)."""
    try:
        t = Path(path).read_text().strip()
        return int(t) if t.isdigit() else None
    except OSError:
        return None


# 12-03: memory.current counts page cache, which the kernel drops under pressure; the room read
# 6.4 GB used of 6.8 with only 224 MB anon and 4.7 GB file, so the burn ran 2 sessions, not ~24.
# Cache counts as free except this much, kept as the working cache the runs still need.
CACHE_RESERVE = 1 << 30  # 1 GiB


def _cg_file(path):
    """Bytes a cgroup's memory.stat says the kernel can drop: page cache (`file`) and cached
    file names (`slab_reclaimable`, 1.5 GB of the room on 12-06). 0 when unreadable."""
    try:
        return sum(int(v) for k, _, v in (l.partition(" ") for l in Path(path).read_text().splitlines())
                   if k in ("file", "slab_reclaimable") and v.strip().isdigit())
    except OSError:
        return 0


def room_meminfo(meminfo, root="/sys/fs/cgroup", selfcg="/proc/self/cgroup"):
    """`meminfo` text with MemAvailable and SwapFree replaced by what this process's own cgroup
    leaves, when it (or an ancestor) has a limit: min(memory.high, memory.max) less used, the
    tightest level winning, where used = memory.current - file + min(file, CACHE_RESERVE) (page
    cache is reclaimable, so all of it but a 1 GiB working-cache reserve counts as free). The burn runs in a room capped at memory.high 6.8 GB (the kernel
    throttles past it) and memory.max 10.2 GB (OOM), so the host's MemAvailable
    (12-03: 9 GB free while the room thrashed with ~105 sessions at memory full-stall 98%) and its
    free swap are not room for it. Nor is the room's own swap: it has none, but for what is lent
    to drain it when it is over its limit (12-04). The text is
    unchanged without any limit (no cgroup v2, or unlimited)."""
    try:
        rel = next(l.split(":", 2)[2] for l in Path(selfcg).read_text().splitlines()
                   if l.startswith("0::")).strip("/")
    except (OSError, StopIteration, IndexError):
        return meminfo
    parts = rel.split("/") if rel else []
    room = None
    for n in range(len(parts) + 1):
        d = Path(root).joinpath(*parts[:n])
        hard = _cg_num(d / "memory.max")
        lims = [v for v in (_cg_num(d / "memory.high"), hard and check_slot.planned_max(hard)) if v is not None]
        cur = _cg_num(d / "memory.current")
        if lims and cur is not None:
            f = _cg_file(d / "memory.stat")
            r = (min(lims) - (cur - f + min(f, CACHE_RESERVE))) // 1024
            room = r if room is None else min(room, r)
    if room is None:
        return meminfo
    out = [l for l in (meminfo or "").splitlines()
           if not l.startswith(("MemAvailable:", "SwapFree:", "SwapTotal:"))]
    out.append(f"MemAvailable: {max(0, room)} kB")
    out.append("SwapFree: 0 kB")
    return "\n".join(out) + "\n"


def mem_cap(meminfo, rss_kb, reserve_kb=0):
    """Runs memory can hold: those in flight plus MemAvailable less
    MEM_HEADROOM_KB over their average RSS (RUN_RSS_KB when none runs).
    `reserve_kb` is kept for the checks the runs start (check_slot.reserve_kb): when
    it is not free the cap is under the runs in flight, so the pool shrinks to it.
    None when MemAvailable cannot be read."""
    m = re.search(r"^MemAvailable:\s+(\d+) kB", meminfo or "", re.MULTILINE)
    if not m:
        return None
    sf = re.search(r"^SwapFree:\s+(\d+) kB", meminfo or "", re.MULTILINE)
    room = max(0, int(m[1]) + (int(sf[1]) if sf else 0) - MEM_HEADROOM_KB) - reserve_kb
    each = max(sum(rss_kb) / len(rss_kb), RUN_RSS_FLOOR_KB) if rss_kb else RUN_RSS_KB
    if reserve_kb:  # rss_kb counts each run's checks, which the reserve already holds
        each = RUN_RSS_KB
    return max(0, len(rss_kb) + room // max(1, int(each)))


def mem_detail(meminfo, rss_kb):
    """The memory cap's inputs in words, for the width line after its dot: "memory 6.2 GB
    available less 4 GB kept free, 250 MB a run, swap 4.0/4.0 GB used". owner 11-03 ("it says
    memory is the limiter but memory looks fine"): available is MemAvailable (free plus the
    cache the kernel can drop, no swap), and the MEM_HEADROOM_KB kept for the bridge and
    Docker comes off it first, so 6 GB available holds ~8 more runs, not ~24. None unread."""
    def kb(name):
        m = re.search(rf"^{name}:\s+(\d+) kB", meminfo or "", re.MULTILINE)
        return int(m[1]) if m else None
    avail = kb("MemAvailable")
    if avail is None:
        return None
    gb = lambda k: f"{k / 1048576:.1f}"
    each = max(sum(rss_kb) / len(rss_kb), RUN_RSS_FLOOR_KB) if rss_kb else RUN_RSS_KB
    out = f"memory {gb(avail)} GB available"
    if MEM_HEADROOM_KB:
        out += f" less {MEM_HEADROOM_KB / 1048576:g} GB kept free"
    out += f", {each / 1024:.0f} MB a run"
    st, sf = kb("SwapTotal"), kb("SwapFree")
    if st and sf is not None:
        out += f", swap {gb(st - sf)}/{gb(st)} GB used (free swap counts as room)"
    return out


def cpu_cap(others, burn, cores, runs):
    """Runs the cores other load leaves idle can hold: (cores - others) over one
    run's share of the burn's CPU (runs being the burn's claude processes now),
    all in cores. None when no run is in flight or the burn used no CPU to
    measure a run by."""
    if not cores or not runs or not burn or burn <= 0 or others is None:
        return None
    return max(0, int((cores - others) / (burn / runs)))


# The pool scales down in proportion once 1-minute load passes LOAD_PER_CORE
# per core. Burn runs are nice 19 and mostly wait on the API (~0.1-0.17 core
# each), so one per core is idle headroom, not a stall; the bridge stalled at
# 5-10x cores (10-25). 4 since 11-03 (owner: "you can push the load limit i
# don't want to underspend"): at 2 the cap held the pool to 4-5 runs at load
# 10-13 with the week at 68% and 5h left; 4 per core stays under the stall.
LOAD_PER_CORE = 4


def read_load1():
    """The 1-minute load average, None when it cannot be read."""
    try:
        return os.getloadavg()[0]
    except (OSError, AttributeError):
        return None


def load_cap(load1, cores, width):
    """Runs the box's load lets the pool keep: None while load1 is at or under
    LOAD_PER_CORE per core (or unread), else this call's uncapped width scaled
    by that threshold / load1 (never below 1). 2026-10-25 load hit 30-63 on 6
    cores with ~4 annotate runs plus a fetch, stalling the bridge up to 88 s
    despite nice 19; CPU and memory caps both read fine, so load itself is the
    signal. The first version shrank one run at a time, so at a 5-minute
    checkpoint it answered a load of 38 with one fewer run; 11-01 scaled by the
    overshoot instead. That version scaled the PREVIOUS width, a ratchet: once
    at 1, int(1 * 6 / load1) is 0 for any load above 6, so the pool stayed at
    1 until load fell under one per core (11-03: width 1 at load ~6-10 while
    other work used ~3 of 6 cores and each burn run ~0.11-0.17 core, mostly
    waiting on the API). Scaling the width the quota and memory ask for this
    call has no memory of its own past cuts, and one run per core is no stall:
    the bridge stalled at 5-10x cores, so the cap starts at 4x (2x until 11-03)."""
    if load1 is None or not cores:
        return None
    limit = cores * LOAD_PER_CORE
    if load1 <= limit:
        return None
    return max(1, int(max(int(width or 1), 1) * limit / load1))


def cpu_runs(live, span):
    """The runs the burn's CPU over the span is split between: the shell's
    average in flight over it (CT_SPAN_RUNS, after_wave's "at width"), when it
    gives one larger than the claude runs alive now. The shell re-plans before
    it asks for the width, launching nothing meanwhile, so by then most of the
    interval's runs have exited: 2026-10-14 a pool averaging 13.2 runs had 3
    alive, each read as a third of a core, and the cap fell from 25 to 6."""
    try:
        span = float(span or 0)
    except ValueError:
        span = 0.0
    return max(live, span)


def width_for(runs_needed, mem, cpu, current, floor=1):
    """The need (else the current width, else DEFAULT_WIDTH), capped by memory
    (else DEFAULT_CEILING) and by the idle cores (when measured). At least
    floor: 0 for a shell that naps at width 0 (--may-pause), else 1."""
    w = runs_needed if runs_needed is not None else current or DEFAULT_WIDTH
    w = min(w, DEFAULT_CEILING if mem is None else mem)
    if cpu is not None:
        w = min(w, cpu)
    return max(floor, w)


def set_rush(minutes=None):
    """--rush [MINUTES]: flat out until the weekly meter is spent or resets.
    MINUTES is accepted for old callers and unused."""
    home = Path(os.environ.get("CT_MAIN_CHECKOUT") or REPO)
    until = time.time() + weekly_usage.resets_in_hours("weekly")[0] * 3600
    (home / RUSH).write_text(f"{until:.0f}\n")
    (home / RUSH_SPENT_STAMP.format("weekly")).unlink(missing_ok=True)
    print(f"rushing: flat out until the weekly meter is spent or resets at "
          f"{dt.datetime.fromtimestamp(until, dt.timezone.utc).astimezone():%a %H:%M}")
    return 0


def current_width(arg, lines):
    """The width the burn runs now: its argument, else the last one logged."""
    try:
        if int(arg) > 0:
            return int(arg)
    except (TypeError, ValueError):
        pass
    for line in reversed(lines):
        m = WIDTH_LINE.match(line)
        if m and int(m[1]) > 0:
            return int(m[1])
    return None


def _read(path):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return None


def burn_rss_kb():
    """RSS of each `claude -p` run working in this checkout, with the processes
    under it (its annotate_check, 40-120 MB a run on average): a run's cost is
    the tree, and counting the session alone read ~20% low. Anonymous memory (RssAnon), not
    VmRSS: the claude binary's ~95 MB of file pages is mapped once and shared by every run, so
    VmRSS counted it per run and read ~75% high (225 vs 129 MB mean, 12-03)."""
    table, runs = {}, []
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            stat = (proc / "stat").read_text()
            status = (proc / "status").read_text()
            m = (re.search(r"^RssAnon:\s+(\d+) kB", status, re.MULTILINE)
                 or re.search(r"^VmRSS:\s+(\d+) kB", status, re.MULTILINE))
            table[int(proc.name)] = (int(stat[stat.rindex(")") + 2:].split()[1]), int(m[1]) if m else 0)
            args = (proc / "cmdline").read_bytes().split(b"\0")
            if (os.path.basename(args[0]) == b"claude" and b"-p" in args
                    and Path(os.readlink(proc / "cwd")).resolve() == REPO):
                runs.append(int(proc.name))
        except (OSError, ValueError, IndexError):
            continue
    kids = {}
    for pid, (ppid, _) in table.items():
        kids.setdefault(ppid, []).append(pid)
    rss = []
    for run in runs:
        total, todo = 0, [run]
        while todo:
            pid = todo.pop()
            total += table[pid][1]
            todo += kids.get(pid, [])
        rss.append(total)
    return rss


def _procs():
    """{pid: (ppid, cmdline, CPU ticks with reaped children's)} from /proc."""
    table = {}
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            stat = (proc / "stat").read_text()
            f = stat[stat.rindex(")") + 2:].split()
            table[int(proc.name)] = (int(f[1]), (proc / "cmdline").read_bytes(),
                                     sum(int(x) for x in f[11:15]))
        except (OSError, ValueError, IndexError):
            continue
    return table


def burn_ticks(table):
    """CPU ticks of every process tree rooted at a prereset_backfill.sh whose
    parent is not one, so a re-exec or a subshell is counted once."""
    mark = b"prereset_backfill.sh"
    kids = {}
    for pid, (ppid, _, _) in table.items():
        kids.setdefault(ppid, []).append(pid)
    todo = [pid for pid, (ppid, cmd, _) in table.items()
            if mark in cmd and mark not in table.get(ppid, (0, b"", 0))[1]]
    total = 0
    while todo:
        pid = todo.pop()
        total += table[pid][2]
        todo += kids.get(pid, [])
    return total


def busy_ticks(stat):
    """Non-idle ticks since boot from /proc/stat's cpu line."""
    f = [int(x) for x in (stat or "").split("\n", 1)[0].split()[1:9]]
    return sum(f) - f[3] - f[4]


def cpu_load(state_path):
    """(others, burn) in cores since the previous call's sample at state_path,
    when CPU_SPAN_S allows, else over CPU_SAMPLE_S now. None if unread."""
    def sample():
        return time.time(), busy_ticks(_read("/proc/stat")), burn_ticks(_procs())
    try:
        now = sample()
        try:
            then = tuple(float(x) for x in Path(state_path).read_text().split())
        except (OSError, ValueError):
            then = None
        if (not then or len(then) != 3 or not CPU_SPAN_S[0] <= now[0] - then[0] <= CPU_SPAN_S[1]
                or now[2] < then[2]):
            then = now
            time.sleep(CPU_SAMPLE_S)
            now = sample()
        try:
            Path(state_path).write_text(" ".join(str(x) for x in now))
        except OSError:
            pass
    except (OSError, ValueError, IndexError):
        return None
    ticks = (now[0] - then[0]) * os.sysconf("SC_CLK_TCK")
    busy, burn = now[1] - then[1], now[2] - then[2]
    return max(0, busy - burn) / ticks, burn / ticks


def spend_marks(now, window):
    """(meter_rise, marks, the burn's run-hours) over the last `window` seconds: the
    marks are transcript_marks' and, as not the burn's, the cloud batches'. The rise is
    None when the meter was not sampled lately."""
    import cloud_burn
    rise = meter_rise(_read(weekly_usage.SAMPLE_CSV_PATH), now - window, now)
    span = rise[1] * 3600 if rise else window
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    marks, run_hours = transcript_marks(config / "projects", REPO, now - span, now)
    return rise, marks + [(False, w, t) for w, t in cloud_burn.spend(now - span, now)], run_hours


def burn_marks(marks):
    """The burn's (epoch, token weight)s of spend_marks' marks: its runs at home."""
    return [(t, w) for b, w, t in marks if b]


class Spend(NamedTuple):
    """Weekly points an hour: everything but the burn now (`short`, the night's) and to the
    reset (`mean`), and a slot of the pool (`rate`)."""
    short: float
    mean: float
    rate: float
    fit: bool    # they come from the week's fit_spend
    stale: bool  # the meter has no recent sample: short is the mean
    cloud: float | None = None  # the burn's cloud batches' points an hour inside short; None: unknown
    owed: float = 0.0  # points the cloud batches out have yet to spend


def cloud_rate(per_weight, end, hours):
    """The points an hour the cloud batches reported spending over the `hours` up to
    `end`, at `per_weight` points a token weight; None without one."""
    import cloud_burn
    if not per_weight or hours <= 0:
        return None
    return per_weight * sum(w for w, _ in cloud_burn.spend(end - hours * 3600, end)) / hours


def mean_cloud(text, now):
    """The cloud batches' part of other_mean's figure: their rate over the window a
    BRIDGE_MEAN_FILE's fit was made on, at its points a token. None unless that figure
    is a fit's at these prices."""
    got = mean_fresh(text, now, "rest")
    return cloud_rate(fitted(text)[0], now - got[1], BRIDGE_MEAN_WINDOW_S / 3600) if got else None


def bridge_spend(home, lines, now=None, hours=None, spawn=True):
    """The Spend at `now`: `short` over SPEND_WINDOW_S, `mean` bridge_mean's, and `rate` to
    hold for the next `hours`. With the week's fit_spend in home's BRIDGE_MEAN_FILE the
    burn's share is its tokens at the fitted points each, and the rest of the rise
    is everybody else's. Before the first fit, or with no slot_weight yet, the old
    split. With no recent sample (METER_STALE_S) short and mean are both the last mean
    measured (other_mean), and the rate still the fit's, so the width holds as samples
    stop and come back. `cloud` is the cloud batches' rate over the same span as `short`,
    None where `short` is split by tokens alone (it spreads the unseen spend over theirs)."""
    import cloud_burn
    now = now or time.time()
    rise, marks, run_hours = spend_marks(now, SPEND_WINDOW_S)
    burn = burn_marks(marks)
    text = _read(Path(home) / BRIDGE_MEAN_FILE)
    per_weight, week_slot = fitted(text)
    slot = slot_weight(lines, burn, now, hours) or week_slot
    fit = bool(per_weight and slot)
    owed = per_weight * cloud_burn.owed(now) if per_weight else 0.0
    if not rise:
        mean = other_mean(text, now)
        rate = per_weight * slot if fit else week_rate(text)
        return Spend(mean, mean, rate or per_run_rate(lines), rate is not None, True, mean_cloud(text, now), owed)
    fit = fit and rise[1] > 0
    if fit:
        spent = per_weight * sum(w for _, w in burn)
        short, rate = max(0.0, rise[0] - spent) / rise[1], per_weight * slot
    else:
        short, rate = local_split(rise, marks, run_hours)
        rate = capped_rate(rate, per_run_rate(lines))
    mean = bridge_mean(home, now, short, spawn, "rest" if fit else "rate")
    if not fit and week_rate(text) and mean_fresh(text, now, "rest"):
        # Prices or the tokens fitted moved: the refit runs, and the last one's points (not its weights) stand.
        mean = other_mean(text, now)
        cloud = mean_cloud(text, now) if mean >= (short or 0.0) else None
        return Spend(max(short or 0.0, mean), mean, week_rate(text), True, False, cloud, owed)
    return Spend(short, mean, rate, fit, False, cloud_rate(per_weight, now, rise[1]) if fit else None, owed)


def other_mean(text, now):
    """The last measured mean of everything but the burn, from a BRIDGE_MEAN_FILE's text
    whatever its age: the fit's, else the local split's; OTHER_USE_DEFAULT with neither."""
    got = mean_fresh(text, now, "rest") or mean_fresh(text, now)
    return got[0] if got else OTHER_USE_DEFAULT


def local_split(rise, marks, run_hours):
    """split_rates of the rise between the spend_marks: no spend is unseen."""
    return split_rates(rise, sum(w for b, w, _ in marks if not b),
                       sum(w for b, w, _ in marks if b), run_hours)


def week_rate(text):
    """Points a slot spends an hour from a BRIDGE_MEAN_FILE's fit, None with none on file. The
    product of its two weights holds at any price, where fitted's own must match today's."""
    try:
        rec = json.loads(text)
        return float(rec["per_weight"]) * float(rec["slot_weight"]) or None
    except (TypeError, ValueError, KeyError, AttributeError):
        return None


def fitted(text):
    """(points per burn token weight, token weight a slot spends an hour) from a
    BRIDGE_MEAN_FILE's text, None for either it does not hold, and for both when it was
    fitted at other prices or to other tokens (FIT_STAMP)."""
    try:
        rec = json.loads(text)
        if rec.get("prices") != FIT_STAMP:
            return None, None
        return tuple(float(rec[k]) if rec.get(k) else None for k in ("per_weight", "slot_weight"))
    except (TypeError, ValueError, AttributeError):
        return None, None


def mean_fresh(text, now, key="rate"):
    """(rate, age in seconds) from a BRIDGE_MEAN_FILE's text, None if unreadable.
    `key`: "rest", the fit's, or "rate", the local split's."""
    try:
        rec = json.loads(text)
        rate, age = float(rec[key]), now - float(rec["at"])
    except (TypeError, ValueError, KeyError):
        return None
    return (rate, age) if rate >= 0 and age >= 0 else None


BRIDGE_MEAN_MAX_WAIT_S = 6 * 3600


def refresh_wait(tries):
    """Seconds to leave a refresh alone after its `tries`th start without a file."""
    return min(BRIDGE_MEAN_RETRY_S * 2 ** max(0, tries - 1), BRIDGE_MEAN_MAX_WAIT_S)


def refresh_running(lock):
    """Whether a refresh holds `lock` (a flock on the .lock file, which dies with it):
    a slow one was started again after BRIDGE_MEAN_RETRY_S, two at once at ~450 MB each."""
    import fcntl
    try:
        with open(lock) as fh:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
    except OSError:
        pass
    return False


def bridge_mean(home, now, short, spawn=True, key="rate"):
    """The points an hour to project to the reset for everything but the burn: its rate over
    BRIDGE_MEAN_WINDOW_S, from the file in home. A value older than the TTL
    still serves while a refresh runs; with none, the `short` rate stands.
    The refresh is detached and tried at most every BRIDGE_MEAN_RETRY_S."""
    path = Path(home) / BRIDGE_MEAN_FILE
    got = mean_fresh(_read(path), now, key)
    # A file from before the fit (no per_weight, not even null) or at other prices is measured again at once.
    if spawn and (got is None or got[1] > BRIDGE_MEAN_TTL_S or '"per_weight"' not in _read(path)
                  or f'"prices": "{FIT_STAMP}"' not in _read(path)):
        lock = Path(str(path) + ".lock")
        tries = 0
        try:
            stamped = lock.stat().st_mtime
            try:
                tries = int(lock.read_text().split()[1])
            except (OSError, ValueError, IndexError):
                tries = 0
            # Each start that left no file (it failed, or was killed) doubles the wait, so a
            # refresh that cannot finish costs a few runs a day, not one every half hour.
            recent = now - stamped < refresh_wait(tries)
        except OSError:
            recent = False
        if not recent and not refresh_running(lock):
            try:
                lock.write_text(f"{now:.0f} {tries + 1}\n")
                subprocess.Popen([sys.executable, str(Path(__file__).resolve()),
                                  "--refresh-bridge-mean", str(home)],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
            except OSError as exc:
                print(f"bridge mean: refresh not started: {exc}", file=sys.stderr)
    return short if got is None else got[0]


def refresh_bridge_mean(home):
    """--refresh-bridge-mean HOME: measure everything but the burn over
    BRIDGE_MEAN_WINDOW_S, the points per token (fit_spend) and the burn's tokens per
    slot-hour, into HOME's BRIDGE_MEAN_FILE (whole, so no reader sees half). "rate" is
    the recorded tokens' split, which the fit's "rest" replaces wherever the burn's
    rate is the fit's too (bridge_spend), so the two always come from one estimate;
    with no fit "rest" and "per_weight" are null. The last known slot_weight is kept
    while the log holds too few intervals for a new one."""
    import fcntl
    path = Path(home) / BRIDGE_MEAN_FILE
    hold = None
    try:  # held to exit: bridge_mean starts no second refresh meanwhile
        hold = open(str(path) + ".lock")
        fcntl.flock(hold, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("bridge mean: another refresh is running", file=sys.stderr)
        return 1
    except OSError:
        pass
    now = time.time()
    rise, marks, run_hours = spend_marks(now, BRIDGE_MEAN_WINDOW_S)
    if not rise:
        print("bridge mean: meter unread", file=sys.stderr)
        return 1
    burn = burn_marks(marks)
    rows = meter_rows(_read(weekly_usage.SAMPLE_CSV_PATH), now - BRIDGE_MEAN_WINDOW_S, now)
    rate, _ = local_split(rise, marks, run_hours)
    rest, per_weight = fit_spend(rows, marks) or (None, None)
    lines = (_read(Path(home) / ".prereset.debug.log") or "").splitlines()
    slot = slot_weight(lines, burn, now) or fitted(_read(path))[1]
    path = Path(home) / BRIDGE_MEAN_FILE
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"at": now, "rate": rate, "rest": rest, "per_weight": per_weight,
                               "slot_weight": slot, "prices": FIT_STAMP}) + "\n")
    tmp.replace(path)
    with contextlib.suppress(OSError):
        os.unlink(str(path) + ".lock")  # a file stands: the next start waits for its TTL, not a back-off
    print(f"bridge mean {rate:.3f} pts/h over {BRIDGE_MEAN_WINDOW_S / 86400:g} days, "
          + ("no fit" if rest is None else f"fitted {rest:.3f} with the spend not seen here"))
    return 0


def capacity_rate(mem, rate, bridge):
    """Weekly points an hour the machine can spend: PLAN_SHARE of the memory
    cap's runs at the per-run rate, plus the bridge's own. None unread."""
    if not rate or rate <= 0:
        return None
    runs = DEFAULT_CEILING if mem is None else mem
    return PLAN_SHARE * runs * rate + max(0.0, bridge or 0.0)


def show_resets():
    """--resets: the manual resets free before the natural one and the plan."""
    now = time.time()
    hours_left, _ = weekly_usage.resets_in_hours("weekly")
    pct = weekly_usage.usage_pct("weekly")
    until = now + hours_left * 3600
    used = used_resets(now)
    home = Path(os.environ.get("CT_MAIN_CHECKOUT") or REPO)
    away = owner_away(now)
    natural = no_manual_resets(home, now)
    anchor = known_left(_read(anchor_path()), used, now)
    slots = [] if natural else spendable(capped_slots(reset_slots(used, now), anchor),
                                        reserve_at(now))
    spend = bridge_spend(home, (_read(home / ".prereset.debug.log") or "").splitlines(),
                         now, hours_left, spawn=False)
    bridge, rate = spend.short, spend.rate
    cap = capacity_rate(ceiled(mem_cap(room_meminfo(_read("/proc/meminfo")), burn_rss_kb(),
                                       check_slot.reserve_kb())), rate, bridge)
    sleep = awake.load(home, now)
    k, fill, need_rate = reset_plan(pct, now, until, slots, cap, sleep)
    renews = renewal_aim(now, until, sleep, away)
    if not k and renews is not None:
        k, fill, need_rate = renewal_plan(pct, now, renews)
    night = night_guard(pct, now, hours_left, (k, fill, need_rate), rate, bridge, sleep,
                        natural and k == 0,
                        cap if rush_active(_read(home / RUSH), pct, now) else None,
                        spend.cloud, spend.owed)
    def at(t):
        return f"{dt.datetime.fromtimestamp(t, PACIFIC):%a %m-%d %H:%M} Pacific"
    tally = (f"{anchor} of {MANUAL_RESETS} manual resets left (owner's count)" if anchor is not None
             else f"{len(used)} of {MANUAL_RESETS} manual resets used")
    tally += f", {MANUAL_RESETS} again from {at(renewal(now))}"
    print(f"weekly {pct:g}%, natural reset {at(until)}; {tally}; free before it: {', '.join(map(at, slots)) or 'none'}")
    if away is not None:
        print(f"owner away until {at(away)}: no manual resets planned, the meter fills to "
              f"{EXHAUSTED:g}% at the natural reset, no night guard")
    elif renews is not None and k and not slots:
        print(f"no manual reset to use now: the meter fills to {EXHAUSTED:g}% at {at(renews)}, "
              f"when he can use one of the renewed ones")
    elif natural:
        print(f"natural-only until {at(float(_read(home / NATURAL_ONLY)))}: no manual resets "
              f"planned, the meter fills to {EXHAUSTED:g}% at the natural reset, no night guard")
    print(f"plan: {k} manual resets, meter to {EXHAUSTED:g}% by {at(fill)} at "
          f"{need_rate:.2f} pts/h (capacity {cap if cap is None else round(cap, 2)} pts/h, "
          f"bridge {bridge:.2f} pts/h{', its mean: no recent sample' if spend.stale else ''})")
    runs = paced_need(pct, max(AIM_MIN_H, (fill - now) / 3600), rate, spend.mean)
    if night is not None and runs is not None:
        runs = min(runs, night[0])
    print(f"next fill: {at(fill)}, burn width now {runs} runs"
          + (f" at {rate:.2f} pts per run-hour" if rate else ""))
    print("overnight: the meter is due full before his bedtime" if night is None else
          f"overnight: at most {night[0]} runs until {at(night[1])}, so the bridge alone at "
          f"{NIGHT_BRIDGE_FACTOR:g}x after his bedtime stays under {EXHAUSTED - NIGHT_GUARD:g}%")
    if rush_active(_read(home / RUSH), pct, now):
        print("rushing: the burn runs flat out at the memory cap, on the rush model "
              "(prereset_backfill.sh RUSH_MODEL); the pace and overnight cap above are unused")
    print("\n".join(awake.describe(sleep, now)))
    return 0


def set_resets_left(arg):
    """--resets-left N: record the owner's own count of manual resets left, now."""
    try:
        left = int(arg)
    except (TypeError, ValueError):
        print("resets-left: need a whole number, e.g. --resets-left 1", file=sys.stderr)
        return 2
    anchor_path().write_text(json.dumps({"left": max(0, left), "at": int(time.time())}) + "\n")
    print(f"resets-left: {max(0, left)} of {MANUAL_RESETS} manual resets left, written to {anchor_path()}")
    return 0


def set_natural_only(arg):
    """--natural-only [UNTIL_EPOCH]: write NATURAL_ONLY so the burn plans no
    manual resets until then (default: the current natural reset)."""
    now = time.time()
    try:
        until = float(arg) if arg else now + weekly_usage.resets_in_hours("weekly")[0] * 3600
    except (TypeError, ValueError, *weekly_usage.READ_ERRORS) as exc:
        print(f"natural-only: no end time: {exc}", file=sys.stderr)
        return 1
    home = Path(os.environ.get("CT_MAIN_CHECKOUT") or REPO)
    (home / NATURAL_ONLY).write_text(f"{until:.0f}\n")
    print(f"natural-only until {dt.datetime.fromtimestamp(until, PACIFIC):%a %m-%d %H:%M} "
          f"Pacific ({until:.0f}) in {home / NATURAL_ONLY}")
    return 0


#: why_width's words for a hold the planner chose, which stops the cloud lane too: no machine is short of
#: anything. tools/burn_log.py asks held_by_plan, so an idle pool in one raises no alarm.
HOLD_OVERNIGHT = "holding back so the other rooms alone can't use up the weekly quota"
HOLD_ON_PACE = "on pace: the weekly quota is on track without more runs"
HOLD_BY_HAND = "limited by hand while other work has first call"


def held_by_plan(why):
    """True when a width of 0 for the reason `why` is meant, at home and in the cloud."""
    return why.startswith((HOLD_OVERNIGHT, HOLD_ON_PACE, HOLD_BY_HAND))


def why_width(w, need, mem, cpu, busy, held, night, detail=None):
    """The cap that set width `w`, in plain words (the first of these that is at or
    under `w`: memory pressure, a busy machine, memory, cpu, the overnight cap, the
    quota pace), or None when none binds. `night` is night_guard's (runs, wake epoch)."""
    if held is not None and held <= w:
        return "memory pressure on the machine"
    if busy is not None and busy <= w:
        return "the machine is busy"
    if mem is not None and mem <= w:
        free = detail.replace("memory ", "", 1) if detail else "not enough"
        return f"waiting for memory: {free}"
    if cpu is not None and cpu <= w:
        return "waiting for idle cores on the machine"
    if night is not None and night[0] <= w and (need is None or night[0] <= need):
        return f"{HOLD_OVERNIGHT} before the owner wakes ({abt(night[1])})"
    if need is not None and need <= w:
        return HOLD_ON_PACE
    return None


def named_caps(w, need, night, held_width, rushing=False):
    """The caps besides memory, cpu, load and pressure that the width line names, as
    "name N" parts, so tools/burn_log.py (which names the first cap equal to the width)
    and tools/burn_review.py can say what held a width that no machine cap explains:
    `overnight N` when the overnight cap binds (a rush shows its pace as "rush", so the
    cap was otherwise only in the words after the dot), and `pace unknown N` when no
    pace could be worked out (the meter unread, or no burn rate yet) and the width is
    the last one held, N (12-06: 0.8h at width 1 with no cap named)."""
    out = []
    if night is not None and night[0] <= w and (need is None or night[0] <= need):
        out.append(f"overnight {night[0]}")
    if need is None and not rushing and held_width is not None:
        out.append(f"pace unknown {held_width}")
    return out


NAMED_CAPS_CASES = [
    ((1, 1, (1, 0), None), ["overnight 1"]),            # the pace held to the overnight cap
    ((1, 1, (1, 0), None, True), ["overnight 1"]),      # a rush held to it: its pace reads "rush"
    ((1, 1, (3, 0), None), []),                         # an overnight cap over the width binds nothing
    ((5, 5, None, None), []),                           # on pace: the pace names itself
    ((1, None, None, 1), ["pace unknown 1"]),           # no pace: the last width held
    ((1, None, None, 1, True), []),                     # a rush always has its pace
]


def publish(path, need, mem, cpu, w, why=None):
    """The plan for the OCR queues' burn-first gate (mem_gate.burn_starved),
    replaced whole so a reader never sees half of it. `why` is the cap that set
    the width (why_width), which the burn's shell shows when it pauses."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(json.dumps({"need": need, "mem": mem, "cpu": cpu, "width": w,
                                   "why": why}) + "\n")
        tmp.replace(path)
    except OSError as exc:
        print(f"width: {path} not written: {exc}", file=sys.stderr)


def ceiled(mem):
    """The memory cap held to a small footprint's ceiling (tools/footprint.py);
    `mem` itself when off."""
    top = footprint.burn_width()
    return mem if top is None else top if mem is None else min(mem, top)


def width(arg=None, floor=1):
    """The width to keep in flight here (widths)."""
    return widths(arg, floor)[0]


def widths(arg=None, floor=1):
    """(the width to keep in flight here, the runs the quota allows wherever they are), from the
    live weekly meter and reset, the bridge's measured spend, the burn's rate and last width, and
    the machine. The second is what the burn's cloud lane goes by: no cap of this machine's (its
    hours, disk, memory, cores, a burn limit's number of runs) is in it; None when the meter does
    not tell. The inputs go to stderr."""
    home = Path(os.environ.get("CT_MAIN_CHECKOUT") or REPO)
    lines = (_read(home / ".prereset.debug.log") or "").splitlines()
    current = current_width(arg, lines)
    runs_needed = bridge = rate = proj = pct = hours_left = plan = night = None
    slots = []
    cloud, owed = None, 0.0
    rushing = natural = fit = stale = False
    choice = None
    rss = burn_rss_kb()
    meminfo = room_meminfo(_read("/proc/meminfo"))
    mem = mem_cap(meminfo, rss, check_slot.reserve_kb())
    try:
        now = time.time()
        pct = weekly_usage.usage_pct("weekly")
        hours_left, _ = weekly_usage.resets_in_hours("weekly")
        bridge, proj, rate, fit, stale, cloud, owed = bridge_spend(home, lines, now, hours_left)
        sleep = awake.load(home, now)
        renews = None
        if hours_left is not None and hours_left > 0 and pct is not None:
            used = used_resets(now)
            left = max(0, MANUAL_RESETS - len(used))
            anchor = known_left(_read(anchor_path()), used, now)
            left = left if anchor is None else min(left, anchor)
            away = owner_away(now)
            renews = renewal_aim(now, now + hours_left * 3600, sleep, away)
            choice = auto_rush(home, left, now + hours_left * 3600, now, away, renews)
        stamp = _read(home / RUSH)
        armed = stamp is not None
        if armed:
            if rush_disarmed(stamp, pct, now):
                (home / RUSH).unlink(missing_ok=True)
            else:
                rushing = rush_active(stamp, pct, now)
        aim_h = hours_left
        if hours_left is not None and hours_left > 0 and pct is not None:
            until = now + hours_left * 3600
            natural = no_manual_resets(home, now)
            slots = [] if natural else spendable(capped_slots(reset_slots(used, now), anchor),
                                              reserve_at(now))
            plan = reset_plan(pct, now, until, slots, capacity_rate(ceiled(mem), rate, bridge), sleep)
            if not plan[0] and renews is not None:
                # Full before the natural reset takes a reset only he can press: his night is guarded.
                plan, natural = renewal_plan(pct, now, renews), False
            if plan[0]:
                aim_h = max(AIM_MIN_H, (plan[1] - now) / 3600)
        due = armed or reset_due(plan, slots, now)
        rush_notify(home, "weekly", pct, rush_wake, now, due,
                    None if armed else
                    f"The burn has spent the weekly meter ({pct:g}%) and a reset is free: "
                    f"reset it now ({plan[0] if plan else 0} planned before the natural reset). "
                    f"The burn resumes by itself once it falls.", sleep)
        runs_needed = paced_need(pct, aim_h, rate, proj)
        night = night_guard(pct, now, hours_left, plan, rate, bridge, sleep, natural,
                            capacity_rate(ceiled(mem), rate, bridge) if rushing else None, cloud, owed)
        if night is not None and runs_needed is not None and night[0] < runs_needed:
            runs_needed = night[0]
    except weekly_usage.READ_ERRORS as exc:  # an unread meter leaves the need unknown
        print(f"width: meter unread: {type(exc).__name__}: {exc}", file=sys.stderr)
    load = cpu_load(home / CPU_STATE)
    runs = cpu_runs(len(rss), os.environ.get("CT_SPAN_RUNS"))
    cpu = cpu_cap(*load, os.cpu_count(), runs) if load else None
    if rushing:  # flat out: memory is the only cap, save the owner's night
        runs_needed = DEFAULT_CEILING if mem is None else mem
        cpu = None
        # 11-19 owner, at 91% while rushing at width 13 at his bedtime: "at this burn rate
        # you will run out while i'm sleeping". A rush ends in a manual reset only he can
        # press, so a meter spent in his night locks every room out until he wakes: the
        # overnight cap binds the rush too.
        if night is not None and night[0] < runs_needed:
            runs_needed = night[0]
    anywhere = min(DEFAULT_CEILING, night[0] if night else DEFAULT_CEILING) if rushing else runs_needed
    if batch_hold.limit_spent(pct, time.time()):
        anywhere = 0
    limit = batch_hold.burn_limit(pct, time.time())
    if limit is not None and (runs_needed is None or limit < runs_needed):
        runs_needed = limit
    else:
        limit = None  # in force or not, it does not bind
    w = width_for(runs_needed, mem, cpu, current, floor)
    busy = load_cap(read_load1(), os.cpu_count(), w)
    if busy is not None and w > busy:
        w = busy
    held, pressure = mem_pressure.cap(home / PRESSURE_STATE, len(rss))
    if held is not None and w > held:
        w = held
    top = footprint.burn_width()
    if top is not None and w > top:
        w = top
    full = floor == 0 and footprint.disk_short()  # only a shell that naps at width 0 can be told to stop
    closed = floor == 0 and footprint.closed()
    if full or closed:
        w = 0
    detail = mem_detail(meminfo, rss)
    why = ("the disk is under the free-space floor" if full else
           "outside this machine's hours" if closed else
           "this machine's small-footprint ceiling" if top is not None and w >= top else "the weekly meter could not be read" if pct is None and w == 0 else
           HOLD_BY_HAND if limit is not None and w >= limit else
           why_width(w, runs_needed, mem, cpu, busy, held, night, detail))
    # A burn that starts nothing here needs no cores kept for it (mem_gate.burn_starved).
    publish(home / mem_gate.BURN_STATE, 0 if full or closed else runs_needed, ceiled(mem), cpu, w, why)
    shown = (f"{bridge:.1f} pts/h" if bridge is not None else "unread")
    if stale:
        shown += " (its mean: no recent sample)"
    elif proj is not None and proj != bridge:
        shown += f" (projected at {proj:.1f} pts/h)"
    if cloud is not None:
        shown += f", {standing(bridge, cloud):.1f} of it without the cloud batches"
    if owed >= 0.05:
        shown += f", {owed:.1f} pts still to come from batches out"
    if rate:
        shown += f", a run {rate:.2f} pts/h{' (fitted)' if fit else ''}"
    cores = (f"others {load[0]:.2f} burn {load[1]:.2f} over {runs:g} runs of {os.cpu_count()} cores"
             if load else "cores unread")
    at = (f"{pct:g}% now, {hours_left:.1f}h to its reset"
          if pct is not None and hours_left is not None else "meter unread")
    aim = (f", aiming {aim_hours(hours_left):.2f}h out"
           if hours_left is not None and hours_left > 0 else "")
    if plan and plan[0]:
        aim = (f", {plan[0]} manual resets planned, next fill "
               f"{dt.datetime.fromtimestamp(plan[1], PACIFIC):%a %H:%M} Pacific at {plan[2]:.1f} pts/h")
    if night is not None:
        aim += (f", overnight cap {night[0]} to his wake "
                f"{dt.datetime.fromtimestamp(night[1], PACIFIC):%a %H:%M} Pacific")
    dash = lambda v: "—" if v is None else v
    # "width W (cap: ...)" is the part that says how wide and why; what follows the dot
    # changes every call, so the burn prints this line only when the part before it does.
    # Rushing, the need IS the memory cap (flat out), so it is shown as "rush", not as a pace
    # that always ties memory (11-03: "memory 15 ... quota pace 15" on every line, and the log
    # said memory binds while the meter, not the machine, was the reason to go that wide).
    pace = "rush" if rushing else runs_needed
    # The rush decision rides in the caps (";" inside, so the ", " split there
    # keeps it whole), so a change prints the line again and burn_log.py says it.
    plan_words = f", reset plan {choice}" if choice else ""
    # The width width_for starts from when there is no pace (rushing always has one).
    hold = None if rushing or runs_needed is not None else (current or DEFAULT_WIDTH)
    named = "".join(f"{c}, " for c in named_caps(w, runs_needed, night, hold, rushing))
    if full:
        named += "disk floor 0, "
    elif closed:
        named += "home hours 0, "
    elif top is not None and w == top:
        named += f"ceiling {top}, "
    print(f"width {w} (cap: memory {dash(mem)}, cpu {dash(cpu)}, load {dash(busy)}, "
          f"{f'pressure {held}, ' if held is not None and held <= w else ''}{named}"
          f"quota pace {dash(pace)}{plan_words}) · weekly {at}{aim}; bridge {shown}; {cores}; "
          f"{detail + '; ' if detail else ''}{pressure + '; ' if pressure else ''}was {current}", file=sys.stderr)
    return w, anywhere


def self_test():
    """The backlog order: a puzzle whose blog names an indicator none of our
    annotations links yet jumps the queue, weighted by that indicator's clues."""
    # The cases name their own rows: the live re-annotation list is not theirs.
    import shape_queue
    shape_queue.PATH = Path(os.devnull).parent / "no-such-shape-list.json"
    # queue, {puzzle: pairs its blog gives}, {unlinked pair: clues}, pinned -> order
    A, B = ("anagram", "UPSIDEDOWN"), ("reversal", "UP")
    covers = [
        # a puzzle covering an unlinked indicator jumps the queue
        (["new", "mid", "old"], {"old": {A}}, {A: 5}, (), ["old", "new", "mid"]),
        # once annotated the pair is linked, so it no longer counts: nothing jumps
        (["new", "mid", "old2"], {"old2": {A}}, {}, (), ["new", "mid", "old2"]),
        # one common indicator beats two rare ones
        (["a", "b", "c"], {"b": {A}, "c": {B, ("hidden_word", "IN")}},
         {A: 10, B: 1, ("hidden_word", "IN"): 1}, (), ["b", "c", "a"]),
        # a pair counts once: the second puzzle giving only it stays in place
        (["a", "b", "c"], {"b": {A}, "c": {A}}, {A: 5}, (), ["b", "a", "c"]),
        # ties keep queue order (newest first)
        (["a", "b", "c"], {"b": {A}, "c": {B}}, {A: 3, B: 3}, (), ["b", "c", "a"]),
        # puzzles a lockout cut off still resume first
        (["r", "a", "b"], {"b": {A}}, {A: 5}, ("r", "gone"), ["r", "b", "a"]),
    ]
    global TODAY
    TODAY = dt.date(1950, 1, 1)
    bad = (cover_self_test(covers) + width_self_test() + tag_self_test()
           + first_self_test() + backlog_self_test() + small_self_test() + fresh_self_test()
           + reannotate_self_test() + redo_pin_self_test() + best_effort_self_test()
           + withheld_blank_self_test() + clue_doubts_self_test() + left_out_self_test()
           + anchor_self_test() + away_self_test())
    n = (len(covers) + len(WIDTH_CASES) + len(NEED_CASES) + len(MEM_CASES) + len(MEM_DETAIL_CASES)
         + len(CPU_CASES) + len(LOAD_CASES) + len(METER_CASES) + len(REPLAY_CASES) + 21 + len(TAG_CASES) + 2 + len(FIRST_CASES) + 3 + 4
         + len(BACKLOG_CASES) + 4 + 4 + 3 + len(RUSH_CASES) + len(RUSH_OFF_CASES) + 3 + 6
         + 4 + 5 + len(PLAN_CASES) + 5 + 4 + 4
         + 5 + 6 + 1 + 5 + len(SLEEP_PLAN_CASES) + len(OVERNIGHT_CASES) + len(GUARD_CASES) + 2 + 2)
    print(f"prereset plan self-test FAILED: {bad} of {n}" if bad
          else f"prereset plan self-test: {n} cases pass")
    return 1 if bad else 0


# (need, memory cap, cpu cap, current width) -> width
WIDTH_CASES = [
    ((3, 3, None, 3), 3),          # 11-11: rushing at 2.9 GB free under a 4 GB reserve, 3 runs alive: 3, not 348
    ((4, 40, 40, 14), 4),          # on track: the need, however small
    ((26, 40, 40, 14), 26),        # behind: wider than now
    ((26, 8, 40, 14), 8),          # memory holds 8
    ((26, 40, 6, 14), 6),          # the idle cores hold 6
    ((26, 40, None, 14), 26),      # CPU unmeasured: no cap
    ((None, None, None, None), DEFAULT_WIDTH),  # nothing readable
    ((None, 40, 40, 9), 9),        # meter unread: keep the current width
    ((60, None, 40, 14), DEFAULT_CEILING),      # memory unread
    ((26, 0, 40, 14), 1),          # no memory free: still one run
    ((26, 40, 0, 14), 1),          # no core idle: still one run
    ((0, 40, 40, 14), 1),          # bridge spends the window: one run without --may-pause
    ((0, 40, 40, 14, 0), 0),       # ...and none for one that naps at 0
    ((26, 40, 0, 14, 0), 0),       # no core idle, for one that naps
]
# (weekly pct, hours to its reset, per-run rate and bridge points an hour in
#  weekly points) -> need; EXHAUSTED is 99. Every need is due at the reset
# (aim_hours), less only AIM_MIN_H.
R = 6.0
NEED_CASES = [(a, w) for a, w in [
    ((89, 10.0, 2.0 / R, 0), 3),     # 10 weekly over 10h at a third a run-hour
    ((59, 10.0, 2.0 / R, 0), 12),    # 40 weekly over 3.33 run-hours a run
    ((99, 10.0, 2.0 / R, 0), 0),     # week spent to EXHAUSTED
    ((100, 10.0, 2.0 / R, 0), 0),    # past it
    ((None, 10.0, 2.0 / R, 0), None),
    ((50, None, 2.0 / R, 0), None),  # reset unread
    ((50, 10.0, 0, 0), None),        # no rate
    # reset passed: a fresh week, 99 points over 168h at a third a run-hour
    ((50, 0.0, 2.0 / R, 0), 2),
    ((100, -0.1, 2.0 / R, 0), 2),    # the meter still shows the week just spent
    # The bridge's projected spend comes off the top: the burn takes the surplus.
    ((59, 10.0, 2.0 / R, 12 / R), 6),    # bridge 20 of the 40, projected to the reset
    ((59, 10.0, 2.0 / R, 35 / R), 0),    # bridge alone spends the week by the reset
    ((59, 10.0, 2.0 / R, None), 12),     # bridge unmeasured: nothing subtracted
    # weekly 10% with 58h to go, bridge 4 an hour, 1.95 a run, 6.5
    ((10, 58.0, 1.95 / 6.5, 4 / 6.5), 3),
    # 2026-10-13 23:00: 73% with 10.5h left, bridge 7.4 an hour from one busy
    # hour, needed 4 aimed at the reset, and the week ended at 90%
    ((73, 10.5, 2.09 / 6.37, 7.4 / 6.37), 4),
    # capacity short: 11% weekly left with 2h to go in 4 run-hours, 16 runs:
    # more than a cpu cap of 3-10 holds, so width_for runs at the cap from now
    # and the need rises as the hours shrink
    ((88, 2.0, 2.0 / R, 0), 16),
    ((88, 1.0, 2.0 / R, 0), 33),
    ((88, 0.05, 2.0 / R, 0), 660),   # the floor: the last checkpoint is finite
]]
# Replays of a week paced every 5 minutes, where the bridge spends less than
# projected and a cap holds the width: (its pct, hours left, per-run rate,
# bridge projected, bridge real, width cap, share of the width really running)
# -> must reach EXHAUSTED (within REPLAY_SLACK) at the reset. This is
# 2026-10-13's night (it ended at 90%).
REPLAY_SLACK = 1.5  # aimed at the reset with no margin: a point or so short is a hit
REPLAY_CASES = [
    (60, 16.0, 2.09 / 6.37, 5.0 / 6.37, 2.5 / 6.37, 8, 0.95),
]


def replay(pct, hours, rate, bridge_proj, bridge_real, cap, share, step=1 / 12):
    """The meter's level at the reset; it is read in whole points, as
    weekly_usage gives it, and spent in steps of five minutes."""
    while hours > 0:
        need = paced_need(int(pct), hours, rate, bridge_proj) or 0
        pct += (min(need, cap) * share * rate + bridge_real) * step
        hours -= step
    return pct
# (csv text, start, end) -> (points, hours) the weekly meter rose
_ROW = "{},seven_day,{},9999999999\n"
METER_CASES = [
    ("".join(_ROW.format(t, p) for t, p in [(0, 10), (1800, 14), (3600, 20)]),
     0, 3600, (10.0, 1.0)),
    # a reset between rows: the fall is skipped, the rise after it counts
    ("".join(_ROW.format(t, p) for t, p in [(0, 90), (1800, 2), (3600, 6)]),
     0, 3600, (4.0, 1.0)),
    # newest row too old to say anything about now
    ("".join(_ROW.format(t, p) for t, p in [(0, 10), (600, 12)]), 0, 3600, None),
    (_ROW.format(3000, 10), 0, 3600, None),
    ("garbage", 0, 3600, None),
    (None, 0, 3600, None),
]
GB = 1024 * 1024
# (meminfo, RSS of runs in flight) -> memory cap
MEM_CASES = [
    (f"MemTotal: 1 kB\nMemAvailable: {6 * GB} kB\n", [], (6 * GB - MEM_HEADROOM_KB) // RUN_RSS_KB),
    (f"MemAvailable: {6 * GB} kB\n", [512000, 512000], 2 + (6 * GB - MEM_HEADROOM_KB) // 512000),
    (f"MemAvailable: 0 kB\n", [], 0),
    # 2026-11-11: no room, 3 seconds-old runs at 7 MB: width = runs alive
    (f"MemAvailable: 0 kB\n", [7000, 7000, 7000], 3),
    # 12-03: free swap counts as room
    (f"MemAvailable: {GB} kB\nSwapFree: {GB} kB\n", [], (2 * GB - MEM_HEADROOM_KB) // RUN_RSS_KB),
    (f"MemAvailable: {6 * GB} kB\n", [7000, 7000, 7000], 3 + (6 * GB - MEM_HEADROOM_KB) // RUN_RSS_FLOOR_KB),
    ("garbage", [], None),
    (None, [], None),
]
# (meminfo, RSS of runs in flight) -> the memory cap's inputs in words (mem_detail)
MEM_DETAIL_CASES = [
    (f"MemAvailable: {6 * GB} kB\nSwapTotal: {4 * GB} kB\nSwapFree: 0 kB\n", [],
     "memory 6.0 GB available, 230 MB a run, swap 4.0/4.0 GB used (free swap counts as room)"),
    (f"MemAvailable: {6 * GB} kB\n", [512000], "memory 6.0 GB available, 500 MB a run"),
    ("garbage", [], None),
]
# (cores other processes use, cores the burn uses, cores, runs) -> cpu cap
CPU_CASES = [
    (0.5, 1.0, 4, 4, 14),     # idle box: 3.5 cores at 0.25 a run
    (3.0, 1.0, 4, 4, 4),      # the bridge busy on 3 cores: the burn shrinks
    (4.0, 1.0, 4, 4, 0),      # nothing idle
    (5.0, 1.0, 4, 4, 0),      # overcommitted
    (0.5, 0.0, 4, 4, None),   # no burn CPU to measure a run by
    (0.5, 1.0, 4, 0, None),   # no run in flight
    (None, 1.0, 4, 4, None),
    (2.13, 0.98, 6, 13.22, 52),  # the span's average, not the 3 alive at the plan (cap 11)
]
# (RUSH's stamp, weekly pct, now) -> rush active
RUSH_CASES = [
    ("2000000\n", 71, 1000000, True),
    ("2000000\n", 99, 1000000, True),
    ("2000000\n", 100, 1000000, False),   # weekly spent
    ("2000000\n", 71, 2000000, False),    # the weekly reset passed
    (None, 71, 1000000, False),
    ("garbage", 71, 1000000, False),
    ("2000000\n", None, 1000000, False),
]
# (RUSH's stamp, weekly pct, now) -> disarmed
RUSH_OFF_CASES = [
    ("2000000\n", 71, 1000000, False), ("2000000\n", 100, 1000000, True),
    ("2000000\n", 71, 2000001, True), ("2000000\n", None, 1000000, False),
    ("garbage", 100, 1000000, False),
]
# (1-minute load, cores, uncapped width) -> load cap
LOAD_CASES = [
    (3.0, 6, 10, None),    # calm: no cap, quota use untouched
    (12.0, 6, 10, None),   # two per core: under
    (9.6, 6, 16, None),    # 2026-11-03: runs idle on the API, not a stall
    (24.0, 6, 10, None),   # exactly four per core: not above
    (26.0, 6, 10, 9),
    (30.0, 6, 16, 12),     # 11-03 ratchet: the uncapped width, not the last one
    (26.0, 6, 1, 1),       # never below 1
    (26.0, 6, 0, 1),
    (60.0, 6, 10, 4),      # swamped: two fifths
    (38.0, 6, 7, 4),       # 2026-11-01: load 38 with 7 runs
    (63.0, 6, 3, 1),
    (None, 6, 10, None),   # unread: no cap
    (30.0, 0, 10, None),
]
# (claude runs alive now, CT_SPAN_RUNS) -> runs the burn's CPU is split between
CPU_RUNS_CASES = [
    (3, "13.22", 13.22),  # the pool drained during the re-plan
    (9, "4.5", 9),        # more alive than the span averaged: those
    (5, "", 5),           # the first interval, or after a nap
    (5, None, 5),
    (5, "junk", 5),
]


GB_KB = 1048576
WHY_CASES = [
    # (w, need, mem, cpu, busy, held, night, detail) -> reason
    ((0, 5, 4, 3, None, None, (0, 1_700_000_000), None),
     "holding back so the other rooms alone can't use up the weekly quota before the owner wakes ("
     + abt(1_700_000_000) + ")"),
    ((0, 5, 0, None, None, None, None, "memory 1.1 GB available less 2 GB kept free"),
     "waiting for memory: 1.1 GB available less 2 GB kept free"),
    ((0, 5, 4, None, None, 0, None, None), "memory pressure on the machine"),
    ((0, 5, 4, None, 0, None, None, None), "the machine is busy"),
    ((0, 0, 4, None, None, None, None, None), "on pace: the weekly quota is on track without more runs"),
    ((3, 9, 4, None, None, None, None, None), None),
]


def room_self_test():
    """room_meminfo over a fake cgroup tree: the room's limit less its current use replaces the
    host's MemAvailable, swap lent to the room is no room for runs, no limit leaves the text."""
    import tempfile
    host = "MemAvailable: 9000000 kB\nSwapFree: 4000000 kB\n"
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "self").write_text("0::/rooms/r\n")
        room = t / "cg" / "rooms" / "r"
        room.mkdir(parents=True)
        (t / "cg" / "rooms" / "memory.high").write_text("max\n")
        for name, v in (("memory.high", 6 * 1048576 * 1024), ("memory.max", 10 * 1048576 * 1024),
                        ("memory.current", 5 * 1048576 * 1024), ("memory.swap.max", 0)):
            (room / name).write_text(f"{v}\n")
        got = room_meminfo(host, t / "cg", t / "self")
        want = f"MemAvailable: {1048576} kB\nSwapFree: 0 kB\n"
        bad = 0
        if got != want:
            print(f"FAIL room_meminfo {got!r} (want {want!r})", file=sys.stderr)
            bad += 1
        (room / "memory.swap.max").write_text(f"{2 * 1048576 * 1024}\n")
        (room / "memory.swap.current").write_text(f"{1048576 * 1024}\n")
        if "SwapFree: 0 kB" not in room_meminfo(host, t / "cg", t / "self"):
            print("FAIL room_meminfo swap room", file=sys.stderr)
            bad += 1
        for n in ("memory.high", "memory.max"):
            (room / n).write_text("max\n")
        # big page cache still leaves room: 5 GB current of which 4 GB file, reserve 1 GiB
        # -> used 2 GB, high 6 GB -> 4 GB room (a 1 GB-room reading without the fix)
        (room / "memory.high").write_text(f"{6 * GB * 1024}\n")
        (room / "memory.swap.max").write_text("0\n")
        (room / "memory.stat").write_text(f"anon {GB * 1024}\nfile {3 * GB * 1024}\nslab_reclaimable {GB * 1024}\n")
        if not room_meminfo(host, t / "cg", t / "self").startswith(f"MemAvailable: {4 * GB} kB"):
            print("FAIL room_meminfo page cache", file=sys.stderr)
            bad += 1
        for n in ("memory.high", "memory.max"):
            (room / n).write_text("max\n")
        if room_meminfo(host, t / "cg", t / "self") != host:
            print("FAIL room_meminfo unlimited", file=sys.stderr)
            bad += 1
    return bad


def width_self_test():
    """The cases above, the rate and current width read off the log, and a
    failed read still giving a positive width."""
    bad = 0
    checks = ([(width_for, a, w) for a, w in WIDTH_CASES]
              + [(paced_need, a, w) for a, w in NEED_CASES]
              + [(mem_cap, (m, r), w) for m, r, w in MEM_CASES]
              # the checks' reserve: off the free memory, and off the runs when it is not free
              + [(mem_cap, (f"MemAvailable: {10 * RUN_RSS_KB} kB\n", [], 4 * RUN_RSS_KB), 6),
                 (mem_cap, ("MemAvailable: 0 kB\n", [RUN_RSS_KB] * 10, 4 * RUN_RSS_KB), 6),
                 (mem_cap, ("MemAvailable: 0 kB\n", [RUN_RSS_KB], 4 * RUN_RSS_KB), 0)]
              + [(mem_detail, (m, r), w) for m, r, w in MEM_DETAIL_CASES]
              + [(cpu_cap, (o, b, c, r), w) for o, b, c, r, w in CPU_CASES]
              + [(load_cap, (l, c, w), x) for l, c, w, x in LOAD_CASES]
              + [(cpu_runs, (n, s), w) for n, s, w in CPU_RUNS_CASES]
              + [(rush_active, (st, h, n), w) for st, h, n, w in RUSH_CASES]
              + [(rush_disarmed, (st, h, n), w) for st, h, n, w in RUSH_OFF_CASES]
              + [(ceiling, (r,), w) for r, w in [(True, 100.0), (False, EXHAUSTED)]]
              + [(meter_rise, (t, a, b), w) for t, a, b, w in METER_CASES]
              + [(why_width, a, w) for a, w in WHY_CASES]
              + [(named_caps, a, w) for a, w in NAMED_CAPS_CASES])
    for fn, args, want in checks:
        if fn(*args) != want:
            print(f"FAIL {fn.__name__}{args} = {fn(*args)} (want {want})", file=sys.stderr)
            bad += 1
    bad += mem_pressure.self_test()
    bad += room_self_test()
    if capped_rate(None, 0.9) != 0.9 or capped_rate(0.5, 0.9) != 0.5 or capped_rate(2.9, 0.9) != 0.9:
        print("FAIL capped_rate", file=sys.stderr)
        bad += 1
    for args in REPLAY_CASES:
        if replay(*args) < ceiling() - REPLAY_SLACK:
            print(f"FAIL replay{args}: short of {ceiling():g}% at the reset", file=sys.stderr)
            bad += 1
    line = "  weekly {}% -> {}% in 0.1h at width 14"
    logged = [line.format(i, i + 3) for i in range(12)] + [line.format(90, 2)]
    # pool lines: 0.5h at 12.5 in flight on average is 6.25 run-hours
    pool = "  weekly {}% -> {}% in 0.5h at width 12.50 (pool of 14)"
    pooled = [pool.format(i, i + 5) for i in range(12)]
    # lines with and without the pool suffix: 12 x 3 + 12 x 5 points over 12 x (1.4 + 6.25)
    mixed = logged[:12] + pooled
    for lines, want in [(logged, 3 / 1.4), (logged[:3], PER_RUN_RATE),
                        (pooled, 5 / 6.25), (mixed, 96 / (12 * 7.65)),
                        # an interval with nothing in flight says nothing
                        (pooled[:9] + [pool.format(5, 9).replace("12.50", "0.00")],
                         PER_RUN_RATE),
                        # 10-23: the rooms' 41 points over 3.5h at width 0.01 are not a run's rate
                        (pooled + [pool.format(38, 79).replace("0.5h at width 12.50", "3.55h at width 0.01")],
                         5 / 6.25)]:
        if abs(per_run_rate(lines) - want) > 1e-9:
            print(f"FAIL per_run_rate of {len(lines)} lines = {per_run_rate(lines)} "
                  f"(want {want})", file=sys.stderr)
            bad += 1
    pools = ["--- pool of 14: a b ---", "x", "--- pool of 9: c ---", "  weekly ...",
             "--- pool of 11: 3 in flight, 40 queued ---", "  [a] started"]
    for arg, lines, want in [("12", pools, 12), (None, pools, 11), ("0", pools, 11),
                             ("x", [], None), ("7", pools, 7),
                             (None, ["--- pool of 0: ---"], None)]:
        if current_width(arg, lines) != want:
            print(f"FAIL current_width({arg!r}, {lines}) = {current_width(arg, lines)} "
                  f"(want {want})", file=sys.stderr)
            bad += 1
    bad += spend_self_test() + tree_self_test() + reset_self_test() + sleep_self_test() + renewal_self_test()
    # The hour is tzdata's (Alberta's offset is the zone file's call); 10:59:40 rounds up a minute.
    when = _utc(2026, 11, 4, 10, 59, 40)
    if not re.fullmatch(r"Wed \d\d:00 ABT", abt(when)):
        print(f"FAIL abt() = {abt(when)!r}, want 'Wed HH:00 ABT'", file=sys.stderr)
        bad += 1
    # 11-08: one reset is always held back, so the rush needs two free.
    for left, want in [(0, (False, f"pacing to {abt(when)} reset; 0 of {MANUAL_RESETS} manual resets left")),
                       (1, (False, f"pacing to {abt(when)} reset; 1 of {MANUAL_RESETS} manual resets left; 1 kept in reserve")),
                       (2, (True, f"rushing; 2 of {MANUAL_RESETS} manual resets left")),
                       (3, (True, f"rushing; 3 of {MANUAL_RESETS} manual resets left"))]:
        got = rush_choice(left, when, when - 3 * 86400)
        if got != want:
            print(f"FAIL rush_choice({left}) = {got!r}, want {want!r}", file=sys.stderr)
            bad += 1
    # 12-20: the last one goes too, until the count starts afresh.
    got = [rush_choice(1, SPEND_ALL[1] + 2 * 86400, t)[0] for t in (SPEND_ALL[0] - 1, *SPEND_ALL)]
    if got != [False, True, False]:
        print(f"FAIL the last reset is spendable only during SPEND_ALL: {got!r}", file=sys.stderr)
        bad += 1
    # 11-18: within RUSH_MIN_H of the natural reset, never rush, whatever is left.
    want = (False, f"pacing to {abt(when)} reset; 5 of {MANUAL_RESETS} manual resets left; natural reset near")
    got = rush_choice(5, when, when - 4 * 3600)
    if got != want:
        print(f"FAIL rush_choice near reset = {got!r}, want {want!r}", file=sys.stderr)
        bad += 1
    real = weekly_usage.usage_pct
    def unreadable(_group):
        raise RuntimeError("no reading")
    weekly_usage.usage_pct = unreadable
    import tempfile
    saved = os.environ.get("CT_MAIN_CHECKOUT")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["CT_MAIN_CHECKOUT"] = tmp  # the live checkout's state stays the burn's
        try:
            import io
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                got = width("7")
            # The width held for want of a pace names that, not "quota pace None".
            said = next((ln for ln in err.getvalue().splitlines() if ln.startswith("width ")), "")
            if "pace unknown 7, quota pace —" not in said:
                print(f"FAIL width() with the meter unread said {said!r} "
                      "(want 'pace unknown 7, quota pace —' in its caps)", file=sys.stderr)
                bad += 1
            # The disk's floor is a 0 with a reason of its own, whatever the other caps allow.
            short, footprint.disk_short = footprint.disk_short, lambda: True
            err = io.StringIO()
            try:
                with contextlib.redirect_stderr(err):
                    floored = width("7", 0)
            finally:
                footprint.disk_short = short
            said = next((ln for ln in err.getvalue().splitlines() if ln.startswith("width ")), "")
            if floored != 0 or "disk floor 0, quota pace" not in said:
                print(f"FAIL width() under the disk's floor = {floored!r}, said {said!r}", file=sys.stderr)
                bad += 1
            with contextlib.redirect_stderr(io.StringIO()):
                got = width("7")
            if not isinstance(got, int) or got < 1:
                print(f"FAIL width() with the meter unread = {got!r} (want a positive int)",
                      file=sys.stderr)
                bad += 1
            plan = json.loads((Path(tmp) / mem_gate.BURN_STATE).read_text())
            if plan.get("width") != got or "cpu" not in plan or plan.get("need") is not None:
                print(f"FAIL width() published {plan} (want width {got}, need None)", file=sys.stderr)
                bad += 1
        finally:
            weekly_usage.usage_pct = real
            if saved is None:
                os.environ.pop("CT_MAIN_CHECKOUT", None)
            else:
                os.environ["CT_MAIN_CHECKOUT"] = saved
    # rush_notify: once per window, an all-clear once when it falls, again next window
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        said = []
        seq = [("weekly", 98, 0), ("weekly", 99, 1), ("weekly", 100, 0), ("weekly", 40, 1), ("weekly", 30, 0),
               ("weekly", 99, 1), ("weekly", None, 0)]
        noon = 1793563200  # 2026-11-01 12:00 Pacific: outside the night
        for name, pct, sent in seq:
            before = len(said)
            rush_notify(Path(tmp), name, pct, said.append, noon)
            if len(said) - before != sent:
                print(f"FAIL rush_notify({name}, {pct}) sent {len(said) - before} (want {sent})",
                      file=sys.stderr)
                bad += 1
    return bad


def _utc(*when):
    return dt.datetime(*when, tzinfo=dt.UTC).timestamp()


# 2026-11-01 14:01:53 UTC: weekly 43%, natural reset Wed 11-04 11:00 UTC, and
# the 14 manual resets of the trailing 30 days (10-01 23:10 just aged out).
NOW = _utc(2026, 11, 1, 14, 1, 53)
NATURAL = _utc(2026, 11, 4, 11)
USED = [_utc(2026, 10, d, h, m) for d, h, m in [
    (3, 13, 29), (4, 21, 33), (9, 21, 48), (11, 4, 0), (12, 12, 0), (16, 5, 34), (17, 17, 44),
    (19, 1, 3), (22, 22, 27), (24, 9, 44), (25, 18, 10), (26, 23, 37), (30, 4, 56), (31, 15, 14)]]
SLOTS = [NOW, USED[0] + RESET_SPAN_S, USED[1] + RESET_SPAN_S]  # free now, Mon 13:29, Tue 21:33 UTC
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
    bad = 0
    for args, (k, hours, rate) in SLEEP_PLAN_CASES:
        got = reset_plan(*args)
        if (got[0] != k or abs((got[1] - args[1]) / 3600 - hours) > 1 / 60
                or abs(got[2] - rate) > 0.01):
            print(f"FAIL reset_plan{args[0], args[4], args[5]} = ({got[0]}, "
                  f"{(got[1] - args[1]) / 3600:.3f}h, {got[2]:.3f}) (want ({k}, {hours}h, {rate}))",
                  file=sys.stderr)
            bad += 1
    for fn, cases in [(overnight_cap, OVERNIGHT_CASES), (night_guard, GUARD_CASES)]:
        for args, want in cases:
            if fn(*args) != want:
                print(f"FAIL {fn.__name__}{args} = {fn(*args)} (want {want})", file=sys.stderr)
                bad += 1
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:  # the 99% wake waits for his learned morning
        said = []
        for now, sent in [(MON22 + 3600, 0), (MON22 + 8.6 * 3600, 1)]:
            before = len(said)
            rush_notify(Path(tmp), "weekly", 99, said.append, now, True, sleep=LEARNED)
            if len(said) - before != sent:
                print(f"FAIL rush_notify at {now} sent {len(said) - before} (want {sent})",
                      file=sys.stderr)
                bad += 1
    return bad


def reset_self_test():
    """Manual resets read off the CSV, the slots they leave, the plan, the
    night, and the 99% wake held for the morning."""
    bad = 0
    def fail(what):
        nonlocal bad
        print(f"FAIL {what}", file=sys.stderr)
        bad += 1
    row = "{:.0f},seven_day,{},{:.0f}\n"
    week = 7 * 86400
    csv = "".join(row.format(*r) for r in [
        (0, 98, 200), (300, 0, 2 * week),            # natural: the drop lands on resets_at
        (600, 100, 2 * week), (900, 0, 2 * week),    # manual
        (1200, 40, 2 * week), (1500, 25, 2 * week),  # a 15-point dip is no reset
        (1800, 100, 2 * week), (2100, 0, 3 * week)])  # manual, resets_at moved
    for args, want in [((csv,), [900.0, 2100.0]), ((csv, 1000), [2100.0]),
                       (("garbage",), []), ((None,), [])]:
        if manual_resets(*args) != want:
            fail(f"manual_resets{args[1:]} = {manual_resets(*args)} (want {want})")
    for text, want in [("2000", True), ("1000", False), ("", False), (None, False), ("x", False)]:
        if natural_only(text, 1500.0) != want:
            fail(f"natural_only({text!r}) = {not want} (want {want})")
    a_night = (50.0, 1000.0, 20.0, (0, 1000.0 + 20 * 3600, 2.0), 1.0, 1.0, None)
    if night_guard(*a_night, natural=True) is not None:
        fail("night_guard holds the meter when the target is the natural reset")
    for args, want in [((USED, NOW, 15), [NOW]), ((USED[2:], NOW, 15), [NOW] * 3),
                       ((USED + [NOW - 60], NOW, 15), []),  # 15 used: none until the renewal
                       (([], NOW, 2), [NOW, NOW])]:
        if reset_slots(*args) != want:
            fail(f"reset_slots of {len(args[0])} = {reset_slots(*args)} (want {want})")
    start = RESET_RENEWS
    for left, at, used, want in [(1, 1000, [], 1),
                                 (1, 1000, [1500.0], 0),         # one spent since his word
                                 (3, 1000, [900.0, 1500.0], 2),
                                 (1, 1000, [900.0], 1),          # before his word: counted in it
                                 (0, -1, [], None),              # said before the allowance renewed
                                 ("nope", 1000, [], None)]:
        text = json.dumps({"left": left, "at": start + at})
        got = known_left(text, [start + t for t in used], start + 2000.0)
        if got != want:
            fail(f"known_left(left {left} at {at}, {used}) = {got} (want {want})")
    if known_left(None, [], start) is not None:
        fail("known_left with no anchor gave a count")
    if spendable(capped_slots(SLOTS, 1)) != [] or capped_slots(SLOTS, 2) != SLOTS[:2] \
            or capped_slots(SLOTS, None) != SLOTS or spendable(capped_slots(SLOTS, 0)) != []:
        fail("capped_slots does not hold the owner's count (1 left: nothing spendable)")
    for args, (k, hours, rate) in PLAN_CASES:
        got = reset_plan(*args)
        if (got[0] != k or abs((got[1] - args[1]) / 3600 - hours) > 1 / 60
                or abs(got[2] - rate) > 0.01):
            fail(f"reset_plan{args[0], args[4]} = ({got[0]}, {(got[1] - args[1]) / 3600:.3f}h, "
                 f"{got[2]:.3f}) (want ({k}, {hours}h, {rate}))")
    for args, want in [(((2, NOW, 0), SLOTS, NOW), True),
                       (((2, NOW + 3600, 1), SLOTS, NOW), False),  # not full yet
                       (((0, NOW, 0), SLOTS, NOW), False),         # no reset planned
                       (((1, NOW, 0), SLOTS[1:], NOW), False),     # none free now
                       ((None, [], NOW), False)]:
        if reset_due(*args) != want:
            fail(f"reset_due{args} = {reset_due(*args)} (want {want})")
    for when, want in [(_utc(2026, 11, 3, 6, 59), False), (_utc(2026, 11, 3, 7), True),
                       (_utc(2026, 11, 3, 14, 59), True), (_utc(2026, 11, 3, 15), False)]:
        if quiet(when) != want:
            fail(f"quiet({when}) = {quiet(when)} (want {want})")
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        said = []
        night, morning = _utc(2026, 11, 3, 10), _utc(2026, 11, 3, 15, 5)
        for pct, now, due, sent in [(99, morning, False, 0),  # no reset free: no wake
                                    (99, night, True, 0),     # 02:00 Pacific: held
                                    (99, morning, True, 1),   # 07:05: woken
                                    (99, morning, True, 0)]:  # once
            before = len(said)
            rush_notify(Path(tmp), "weekly", pct, said.append, now, due)
            if len(said) - before != sent:
                fail(f"rush_notify({pct}, {now}, due={due}) sent {len(said) - before} (want {sent})")
    return bad


def renewal_self_test():
    """The allowance's fixed windows, and the pace to a renewal due before the natural reset."""
    import io
    import tempfile
    bad = 0

    def fail(what):
        nonlocal bad
        print(f"FAIL {what}", file=sys.stderr)
        bad += 1
    renews, hour, span = RESET_RENEWS, 3600, RESET_SPAN_S
    for t, want in [(renews - 1, renews), (renews, renews + span), (renews - span, renews),
                    (renews - span - 1, renews - span), (renews + 2 * span + 5, renews + 3 * span)]:
        if renewal(t) != want:
            fail(f"renewal({t}) = {renewal(t)} (want {want})")
    now, until = renews - 20 * hour, renews + 15 * hour
    morning = {"span": (22.5, 30.5), "last": None}            # up at 12:00 Pacific, when it renews
    night = {"span": (11.0, 14.0), "last": None}              # asleep then, up two hours later
    for args, want in [((now, until, morning), renews),
                       ((now, renews - hour, morning), None),  # the natural reset comes first
                       ((now, until, morning, now + 60), None),  # away: nobody to press it
                       ((now, until, night), renews + 2 * hour),
                       ((now, renews + hour, night), None),    # asleep until past the natural reset
                       ((renews, until, morning), None)]:      # renewed: the next is a window away
        if renewal_aim(*args) != want:
            fail(f"renewal_aim{args} = {renewal_aim(*args)} (want {want})")
    global MANUAL_RESETS
    allowed, MANUAL_RESETS = MANUAL_RESETS, MANUAL_RESERVE
    try:
        if renewal_aim(now, until, morning) is not None:
            fail("renewal_aim counts on a reset that would be kept in reserve")
    finally:
        MANUAL_RESETS = allowed
    # width() end to end on 12-21's numbers: 19%, 0.43 points a run-hour, 2.2 an hour elsewhere,
    # none left. 80 points less 20 h of the others' spend is 4 runs; to the natural reset, 0.
    stand_ins = {
        "usage_pct": lambda _g: meter["pct"], "resets_in_hours": lambda _g: ((until - meter["now"]) / hour, None)}
    planner = {"cpu_load": lambda _path: None, "bridge_spend": lambda *_a: Spend(meter["short"], meter["mean"], 0.43, True, False),
               "_read": lambda path, real=_read: "" if str(path) == str(weekly_usage.SAMPLE_CSV_PATH) else real(path)}
    meter = {}
    saved = {k: getattr(weekly_usage, k) for k in stand_ins}, {k: globals()[k] for k in planner}
    env = {k: os.environ.get(k) for k in ("CT_MAIN_CHECKOUT", "RESET_ANCHOR", "OWNER_AWAY", "CT_PRERESET_PAUSE")}
    clock, load, hours = time.time, awake.load, footprint.closed
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(CT_MAIN_CHECKOUT=tmp, RESET_ANCHOR=str(Path(tmp) / "anchor.json"),
                          OWNER_AWAY=str(Path(tmp) / "away.json"))
        anchor_path().write_text(json.dumps({"left": 0, "at": renews - 5 * 86400}))
        for k, v in stand_ins.items():
            setattr(weekly_usage, k, v)
        globals().update(planner)
        awake.load = lambda *_a, **_k: morning
        try:
            for at, pct, (short, mean), away, need, words in [
                    (now, 19, (0.3, 2.2), None, 4, "manual resets renew; 0 of"),
                    (now, 19, (0.3, 2.2), until, 0, "owner away until"),   # paced to the natural reset
                    (now, 99, (0.3, 2.2), None, 0, "manual resets renew; 0 of"),  # hit early: it waits
                    # his night, others at 3 an hour: a pace of 6 runs held to 1 so he does not wake locked out
                    (renews - 13 * hour, 60, (3.0, 0.5), None, 1, "overnight 1"),
                    # renewed: his old count of 0 is void, and the pace is to the natural reset
                    (renews + 60, 45, (0.3, 2.2), None, 3, f"{MANUAL_RESETS} of {MANUAL_RESETS} manual resets left")]:
                meter.update(now=at, pct=pct, short=short, mean=mean)
                time.time = lambda at=at: at
                away_path().write_text(json.dumps({"until": away or 0}))
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    width("5")
                got = json.loads((Path(tmp) / mem_gate.BURN_STATE).read_text())["need"]
                if got != need or words not in err.getvalue():
                    fail(f"width() {(at - renews) / hour:g}h from the renewal at {pct}% needs {got} "
                         f"(want {need}, {words!r}): {err.getvalue()}")
            # The burn limit (tools/batch_hold.py limit): 4 runs of need held to 2, to 0 from its
            # percentage, and to nothing once its time is up. The runs anywhere, the cloud's, are held
            # by the percentage alone, not by this machine's number of runs or its hours.
            os.environ["CT_PRERESET_PAUSE"] = str(Path(tmp) / "prereset.pause")
            away_path().write_text(json.dumps({"until": 0}))
            for pct, ends, runs, shut, need, anywhere in [
                    (19, now + hour, 2, False, 2, 4), (65, now + hour, 2, False, 0, 0), (19, now, 2, False, 4, 4),
                    (19, now + hour, 0, False, 0, 4), (19, now, 2, True, 0, 4), (65, now + hour, 2, True, 0, 0)]:
                footprint.closed = lambda *_, shut=shut: shut
                batch_hold.limit_path().write_text(json.dumps({"runs": runs, "from_pct": 65, "until": ends}))
                meter.update(now=now, pct=pct, short=0.3, mean=2.2)
                time.time = lambda: now
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    here, pace = widths("5", 0)
                if (need == 0 and here != 0) or pace != anywhere or shut != ("home hours 0, " in err.getvalue()):
                    fail(f"widths() at {pct}% under a burn limit of {runs}, closed {shut}, = {here}, {pace} "
                         f"(want {need or "some"}, {anywhere}): {err.getvalue()}")
                got = json.loads((Path(tmp) / mem_gate.BURN_STATE).read_text())["need"]
                if got != need:
                    fail(f"width() at {pct}% under a burn limit of 2 needs {got} (want {need}): {err.getvalue()}")
        finally:
            time.time, awake.load, footprint.closed = clock, load, hours
            for k, v in saved[0].items():
                setattr(weekly_usage, k, v)
            globals().update(saved[1])
            for k, v in env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    return bad


def spend_self_test():
    """The bridge's spend out of a synthetic hour: transcripts read back from
    their tails, a streamed message counted once, the burn picked out by cwd,
    and the meter's rise split between the two by token weight."""
    import tempfile
    bad = 0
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
        found = sorted(p.relative_to(tmp).as_posix() for p in transcript_files(tmp))
        if found != ["-bridge/a.jsonl", "-burn/s1.jsonl", "-burn/s1/subagents/x.jsonl"]:
            print(f"FAIL transcript_files = {found}", file=sys.stderr)
            bad += 1
        other, mine, hours = transcript_spend(tmp, "/burn", start, end)
        # An output token weighs its list price over token_prices.WEIGHT_UNIT: Opus 5.5 $20 -> 4, Haiku 4.5 $5 -> 1.
        # bridge: (100 + 200) x 4 + 500 haiku x 1; burn: 400 x 4 over 0.5h
        want = (300 * 4.0 + 500 * 1.0, 400 * 4.0, 0.5)
        if any(abs(a - b) > 1e-9 for a, b in zip((other, mine, hours), want)):
            print(f"FAIL transcript_spend = {(other, mine, hours)} (want {want})", file=sys.stderr)
            bad += 1
        # 12 points in the hour, split 1700:1600 -> the bridge's 12 x 1700/3300, the burn's 12 x 1600/3300 over 0.5 run-hours
        got = split_rates((12.0, 1.0), other, mine, hours)
        want = (12.0 * 1700 / 3300, 12.0 * 1600 / 3300 / 0.5)
        if any(abs(a - b) > 1e-9 for a, b in zip(got, want)):
            print(f"FAIL split_rates = {got} (want {want})", file=sys.stderr)
            bad += 1
    for args, want in [(((12.0, 1.0), 0, 0, 0), (12.0, None)),  # no tokens: all the bridge's
                       (((12.0, 1.0), 10, 10, 0.1), (6.0, None)),  # too few run-hours
                       ((None, 1, 1, 1), (None, None))]:
        if split_rates(*args) != want:
            print(f"FAIL split_rates{args} = {split_rates(*args)} (want {want})", file=sys.stderr)
            bad += 1
    return bad


# (queue, pinned) -> pinned after first_issues()
FIRST_CASES = [
    # a series' No 1 goes ahead of newer puzzles, behind a cut-off resume
    (["cryptic-30000", "everyman-1", "quiptic-2"], ["r"], ["r", "everyman-1"]),
    # the declared first issue counts, a 1 under a renumbering does not
    (["timesclub-1", "timesclub-20000"], [], ["timesclub-20000"]),
    # no first issue where the number is a date, a reprint or a book position
    (["metro-9516", "globeandmail-1", "book-1001", "book-1"], [], []),
    # pinned once, not twice
    (["listener-1"], ["listener-1"], ["listener-1"]),
]


def _dated(pid, day, annotated=False):
    return {"id": pid, "series": pid.rsplit("-", 1)[0], "date": day,
            "annotated": annotated, "hasSolutions": True}


def first_self_test():
    bad = 0
    # each series' 10 oldest go first, oldest first behind pinned, so 1967
    # outranks 2026; the 11th oldest keeps its queue place, as does the undated
    rows = [_dated(f"times-{i}", f"1974-01-{i:02}") for i in range(1, 12)]
    rows += [_dated("canberra-3", "1967-02-01"), _dated("cryptic-30000", "2026-09-01")]
    queue = ["cryptic-30000", "nodate-1"] + [f"times-{i}" for i in range(11, 0, -1)] + ["canberra-3"]
    got = oldest_per_series(queue, ["r"], rows)
    want = ["r", "canberra-3"] + [f"times-{i}" for i in range(1, 11)] + ["cryptic-30000"]
    if got != want:
        print(f"FAIL oldest_per_series = {got} (want {want})", file=sys.stderr)
        bad += 1
    # The 10 are the series' oldest on file, not the oldest left in the queue:
    # annotating times-1..3 must not pull times-11 up, else the burn walks
    # every series oldest-first, 10 at a time.
    done = [dict(r, annotated=r["id"] in ("times-1", "times-2", "times-3")) for r in rows]
    got = oldest_per_series([q for q in queue if q not in ("times-1", "times-2", "times-3")],
                            [], done)
    want = ["canberra-3"] + [f"times-{i}" for i in range(4, 11)] + ["cryptic-30000"]
    if got != want:
        print(f"FAIL oldest_per_series slides as the oldest are annotated: {got} (want {want})",
              file=sys.stderr)
        bad += 1
    # a row the burn cannot take (no answers, clues unreadable) is not among the n
    blank = [dict(r, hasSolutions=False, clues={"present": 1, "total": 30})
             if r["id"] == "times-1" else r for r in rows]
    if "times-11" not in oldest_per_series(queue, [], blank):
        print("FAIL oldest_per_series counts an untakeable puzzle among the n", file=sys.stderr)
        bad += 1
    bad += head_self_test()
    for queue, pinned, want in FIRST_CASES:
        got = first_issues(queue, list(pinned))
        if got != want:
            print(f"FAIL first_issues({queue}, {pinned}) = {got} (want {want})", file=sys.stderr)
            bad += 1
    return bad


# cut-offs, showcase, No 1, 10 oldest, notable tags, then
# the rest round-robin newest first, whatever order the queue came in.
_HEAD_ROWS = ([_dated(f"cryptic-{22640 + i}", f"2002-{1 + i // 28:02}-{1 + i % 28:02}")
               for i in range(40)]
              + [_dated(f"times-{28780 + i}", f"2024-01-{1 + i:02}") for i in range(5)]
              + [_dated("quiptic-1", "1999-01-01"), _dated("cryptic-30128", "2026-09-30"),
                 _dated("everyman-4000", "2026-09-28")])


def requests_self_test():
    """The hand-request list: its queued ids go first, after a lockout's pins; an id
    drops once its puzzle is fully annotated, one partly hinted stays."""
    import tempfile
    bad = 0
    rows = [_row("cryptic-1", "2026-01-01"), _row("cryptic-2", "2026-01-02"),
            _row("cryptic-3", "2026-01-03"), _row("cryptic-4", "2026-01-04", annotated=True),
            _row("cryptic-5", "2026-01-05", annotated=True, unannotated=2)]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "burn_requests.json"
        path.write_text('["cryptic-1", "cryptic-4", "cryptic-5", "cryptic-9"]')
        want = requested(rows, path)
        if want != ["cryptic-1", "cryptic-5", "cryptic-9"]:
            print(f"FAIL requested = {want} (a fully annotated id drops, an unknown stays)", file=sys.stderr)
            bad += 1
        queue = ["cryptic-1", "cryptic-2", "cryptic-3", "cryptic-5"]
        _, pinned, stages = head_of_queue(queue, ["cryptic-3"], rows, asked=want)
        if pinned[:3] != ["cryptic-3", "cryptic-1", "cryptic-5"] or stages[5] != 2:
            print(f"FAIL head_of_queue with requests pins {pinned} at {stages} "
                  "(want lockout pin, then the requests in list order)", file=sys.stderr)
            bad += 1
        path.write_text("not json")
        if requested(rows, path):
            print("FAIL an unreadable request list is not empty", file=sys.stderr)
            bad += 1
    return bad


def reread_pending_self_test():
    """A cold solve listed in reread_pending.txt goes after every other cold solve, an answered one stays, and a stale
    or missing file lists nothing."""
    import tempfile
    bad = 0
    rows = [_row("cryptic-1", "2025-01-01", solved=False), _row("cryptic-2", "2025-01-02", solved=False),
            _row("cryptic-3", "2025-01-03"), _row("cryptic-4", "2025-01-04", solved=False)]
    ids = [r["id"] for r in rows]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "reread_pending.txt"
        path.write_text("cryptic-4\ncryptic-3\n", encoding="utf-8")
        listed = reread_pending(str(path))
        if listed != {"cryptic-4", "cryptic-3"}:
            print(f"FAIL reread_pending read {sorted(listed)}", file=sys.stderr)
            bad += 1
        plain = head_of_queue(ids, [], rows)[0]
        got = head_of_queue(ids, [], rows, pending=listed)[0]
        want = [i for i in plain if i not in ("cryptic-4",)] + ["cryptic-4"]
        if got != want or got[0] != "cryptic-3" or plain[0] != "cryptic-3":
            print(f"FAIL head_of_queue pending {got} (want {want}: listed cold last, listed answered unmoved)",
                  file=sys.stderr)
            bad += 1
        if reread_pending(str(path), now=time.time() + REREAD_PENDING_MAX_AGE + 60):
            print("FAIL reread_pending read a file over 6 hours old", file=sys.stderr)
            bad += 1
        if reread_pending(str(Path(tmp) / "none.txt")):
            print("FAIL reread_pending read a missing file", file=sys.stderr)
            bad += 1
    return bad


def mostly_order_self_test():
    """Among the cold solves, a recent puzzle keeps its lead, then come those released with most of their answers filed
    (`mostly`), a pending one of them too, then the rest in their order."""
    # self_test() sets TODAY to 1950 so no fixture counts as recent; this one needs a recent puzzle.
    global TODAY
    saved, TODAY = TODAY, dt.date(2026, 12, 1)
    try:
        return _mostly_order_failures()
    finally:
        TODAY = saved


def _mostly_order_failures():
    bad = 0
    rows = [_row(f"cryptic-{n}", day, solved=False)
            for n, day in ((1, "2020-01-01"), (2, "2020-01-02"), (3, "2020-01-03"), (4, TODAY.isoformat()),
                           (5, "2020-01-05"))]
    ids = [r["id"] for r in rows]
    plain = head_of_queue(ids, [], rows)[0]
    for mostly, pending in ((("cryptic-1",), ()), (("cryptic-1",), ("cryptic-1",)), (("cryptic-4", "cryptic-1"), ())):
        got = head_of_queue(ids, [], rows, mostly=mostly, pending=pending)[0]
        want = ["cryptic-4", "cryptic-1"] + [i for i in plain if i not in ("cryptic-4", "cryptic-1")]
        if got != want or plain[0] != "cryptic-4":
            print(f"FAIL head_of_queue mostly={mostly} pending={pending}: {got} (want {want}: the recent one, the mostly "
                  "answered, then the rest)", file=sys.stderr)
            bad += 1
    return bad


def cold_hold_self_test():
    """While cold solves are held, an answered puzzle is no cold start, a puzzle without answers is (clues-only,
    partly keyed or a model's partial solve), a hand request is not held, and a model's partial solve whose
    retry the solve ledger holds out is hinted round its blanks, not solved again. The re-plan drops the held ids
    but never a pin or a request. A puzzle on no hold list is free though no refresh has judged it."""
    import tempfile
    import solutions_wanted
    bad = 0
    rows = [{"id": "a-1", "hasSolutions": True}, {"id": "a-2", "hasSolutions": False},
            {"id": "a-3", "hasSolutions": False, "partial": 2}, {"id": "a-4", "hasSolutions": False, "modelPartial": True},
            {"id": "a-5", "hasSolutions": False, "modelPartial": True}, {"id": "a-6", "hasSolutions": False},
            {"id": "a-9", "hasSolutions": False}]
    saved = solutions_wanted.COLD_HOLD
    with tempfile.TemporaryDirectory() as t:
        solutions_wanted.COLD_HOLD = Path(t) / "hold.tsv"
        solutions_wanted.COLD_HOLD.write_text("".join(f"a-{n}\t9999-01-01\twhy\n" for n in range(1, 7)), encoding="utf-8")
        try:
            got = cold_hold(rows, ("a-6",), ("a-5",))
            # The launch's window (--cold-held-many): the same ids as the gate, a hand request let through, an id the
            # rows do not name judged on its own file.
            many = cold_held_many(["a-1", "a-2", "a-6", "a-7", "a-8", "a-9"], rows, asked=("a-6",),
                                  unknown=lambda i: i == "a-7", solve=())
        finally:
            solutions_wanted.COLD_HOLD = saved
    if got != {"a-2", "a-3", "a-4"}:
        print(f"FAIL cold_hold {sorted(got)} (want a-2 a-3 a-4: a-1 answered, a-5 retry held out, a-6 asked, a-9 on no "
              "hold list and never judged by a refresh)", file=sys.stderr)
        bad += 1
    rows = rows[:-1]
    free = cold_let_go(rows, {"a-2"}, ("a-5",))
    if free != {"a-3", "a-4", "a-6"}:
        print(f"FAIL cold_let_go {sorted(free)} (want a-3 a-4 a-6: a-1 answered, a-2 held, a-5 retry held out)", file=sys.stderr)
        bad += 1
    held = {}
    got = waiting_ids(["a-1", "a-2", "a-3", "a-6"], ("a-3",), ("a-6",), held, cold=got | {"a-6"})
    if got != ["a-2"]:
        print(f"FAIL waiting_ids with cold {got} (want [a-2]: a-3 is a pin, a-6 a request, a-1 answered)", file=sys.stderr)
        bad += 1
    if many != ["a-2", "a-7"]:
        print(f"FAIL cold_held_many {many} (want a-2 a-7: a-1 answered, a-6 asked, a-8 unknown but not held, a-9 unlisted)",
              file=sys.stderr)
        bad += 1
    return bad


def solutions_wanted_self_test():
    """The release rule (tools/solutions_wanted.py): its own self-test."""
    import solutions_wanted
    return solutions_wanted.self_test()


def reread_waiting_self_test():
    """A puzzle listed for a solution reread is put off until its edition's ledger row is read after the fix, then
    back by itself; an unlisted one, a hand request and one with no ledger row are never put off."""
    bad = 0
    ids = sorted(json.loads((Path(__file__).resolve().parent / "data" / "wrong_answers_unsure.json").read_text()))
    a, b = ids[0], ids[1]
    rows = [{"id": i} for i in (a, b, "nobody-1", "nobody-2")]
    old, new = {"readAt": "2000-01-01T00:00:00+00:00"}, {"readAt": "2099-01-01T00:00:00+00:00"}
    held = {a: ("archive", "e1", old), b: ("archive", "e2", old), "nobody-1": ("archive", "e3", old)}
    def read(pid):
        return dict(printed, id=pid)

    printed = {"solutions": {"origin": "published"}, "entries": [
        {"number": 1, "direction": "across", "solution": "TREACLE"}, {"number": 2, "direction": "down", "solution": "PASHA"}]}
    got = reread_waiting(rows, (b,), held, read)
    if got != {a}:
        print(f"FAIL reread_waiting {sorted(got)} (want only {a}: {b} is a hand request, nobody-* unlisted or unread)",
              file=sys.stderr)
        bad += 1
    # the re-plan's own cut: queued ids waiting on a reread leave, a pin and a request stay
    got = waiting_ids([a, b, a, "nobody-1"], (a,), (), held, read=read)
    if got != [b]:
        print(f"FAIL waiting_ids {got} (want [{b}]: {a} is a pinned cut-off, a duplicate counts once)", file=sys.stderr)
        bad += 1
    if waiting_ids([a, b], (), (b,), held, read=read) != [a]:
        print("FAIL waiting_ids took a hand request off the queue", file=sys.stderr)
        bad += 1
    # a cold solve let go waits on no reread; one still held does
    if waiting_ids([a, b], (), (), held, read=read, free=(a,)) != [b] or waiting_ids([a, b], (), (), held, read=read, cold=(a,), free=(b,)) != [a]:
        print("FAIL waiting_ids: a cold solve let go waited on a reread, or a held one did not wait", file=sys.stderr)
        bad += 1
    held[a] = ("archive", "e1", new)
    if reread_waiting(rows, (), held, read=read) != {b}:
        print(f"FAIL reread_waiting after {a}'s edition was read: {sorted(reread_waiting(rows, (), held, read=read))} (want [{b}])",
              file=sys.stderr)
        bad += 1
    # the hold ends where no answer is the printed grid's: the reread could change none of them
    model = {"origin": "model", "model": "opus", "date": "2026-12-05", "check": "2 entries"}
    for name, solutions, want in (
            ("a published grid", {"origin": "published"}, True),
            ("a published grid with one light read by hand", {"origin": "published", "hand": {"1-across": "2026-12-10"}}, True),
            ("a published grid all read by hand",
             {"origin": "published", "hand": {"1-across": "2026-12-10", "2-down": "2026-12-10"}}, False),
            ("a model's solve that kept a printed answer", dict(model, printed={"1-across": "TREACLE"}), True),
            ("a model's solve of every light", model, False),
            ("a write-up's answers", {"origin": "writeup", "blog": "fifteensquared", "url": "https://fifteensquared.net/x/",
                                      "date": "2014-01-03", "check": "2 entries"}, False)):
        got = reread_waiting([{"id": b}], (), held, lambda pid, s=solutions: dict(printed, id=pid, solutions=s)) == {b}
        if got != want:
            print(f"FAIL reread_waiting: {name} {'waits' if got else 'does not wait'}", file=sys.stderr)
            bad += 1
    if reread_waiting([{"id": b}], (), held, lambda pid: None) != {b}:
        print("FAIL reread_waiting let go a puzzle whose file it could not read", file=sys.stderr)
        bad += 1
    if newest_read(held) != new["readAt"] or newest_read({}) != "never":
        print("FAIL newest_read", file=sys.stderr)
        bad += 1
    return bad


def recent_self_test():
    today = dt.date(2026, 10, 20)
    rows = [_dated("a-1", "2026-10-01", True), _dated("a-2", "2026-09-01"),
            _dated("a-3", "2026-10-10"), _dated("a-4", "2025-10-19"),
            _dated("a-5", "2025-10-21", True), _dated("a-6", "2026-10-15"), _dated("a-7", "2026-11-30")]
    queue = ["a-1", "a-3", "a-2", "a-5", "a-6", "a-4", "a-7"]
    got = recent_first(queue, ["a-6"], rows, today)
    # a hinted puzzle (a-1, a-5) is redo work, pinned earlier by redo_first
    want = (["a-6", "a-3", "a-2"], 2)
    if got != want:
        print(f"FAIL recent_first = {got} (want {want})", file=sys.stderr)
        return 1
    return 0


def head_self_test():
    bad = (requests_self_test() + reread_waiting_self_test() + cold_hold_self_test() + mostly_order_self_test() + reread_pending_self_test()
           + solutions_wanted_self_test()
           + recent_self_test())
    # the queue as a re-plan hands it over: ascending, newly eligible at the back
    queue = sorted((r["id"] for r in _HEAD_ROWS), key=lambda i: int(i.rsplit("-", 1)[1]))
    queue.remove("cryptic-30128")
    queue.append("cryptic-30128")
    ordered, pinned, _ = head_of_queue(queue, ["cryptic-22700"], _HEAD_ROWS,
                                       {"times-28782"}, {"cryptic-22670": ["unclued"]})
    oldest = [f"cryptic-{22640 + i}" for i in range(10)]
    want_pins = (["cryptic-22700", "times-28782", "quiptic-1"] + oldest
                 + [f"times-{28780 + i}" for i in (0, 1, 3, 4)] + ["everyman-4000", "cryptic-22670"])
    # oldest first across series: the cryptic's 2002 ten, the Times' 2024 four,
    # the everyman's only one
    if pinned != want_pins:
        print(f"FAIL head_of_queue pins {pinned} (want {want_pins})", file=sys.stderr)
        bad += 1
    rest = [i for i in ordered if i not in pinned]
    if rest[:3] != ["cryptic-30128", "cryptic-22679", "cryptic-22678"]:
        print(f"FAIL head_of_queue's rest is not newest first: {rest[:3]}", file=sys.stderr)
        bad += 1
    if sorted(ordered) != sorted(queue):
        print("FAIL head_of_queue lost or added ids", file=sys.stderr)
        bad += 1
    # an id the index lacks keeps its place at the back; a duplicate is kept
    got = newest_first(["zz-1", "cryptic-22640", "cryptic-22641", "cryptic-22640"], _HEAD_ROWS)
    if got != ["cryptic-22641", "cryptic-22640", "cryptic-22640", "zz-1"]:
        print(f"FAIL newest_first = {got}", file=sys.stderr)
        bad += 1
    return bad


# known, acquired, filed, solved, hinted; an older day that must not be read
_SMALL_DAYS = {
    "2026-10-10": {"times": [10, 10, 10, 10, 0]},
    "2026-10-11": {"genius": [279, 40, 40, 40, 40],        # nothing left to hint
                   "timesclub": [280, 98, 131, 126, 130],  # nearly done, fewest left
                   "quiptic": [1403, 1600, 1600, 1600, 1500],  # nearly done though big
                   "nation": [3529, 429, 257, 190, 167],   # small, fewer left, not near
                   "dimmy": [300, 50, 50, 50, 10],         # known under 500
                   "tls": [1183, 48, 48, 40, 45],
                   "book": [4181, 2737, 1100, 225, 215],
                   "everyman": [4173, 1207, 1207, 1206, 1065],
                   "metro": [None, None, 76, 76, 70],      # no ledger: filed decides
                   "canberra": [4454, 458, 458, 213, 204],  # LAST stays last
                   "toughie": [3772, 3606, 3606, 3567, 651],
                   "times": [29893, 8760, 9714, 4463, 2261]},
}


def small_self_test():
    bad = 0
    want = ["timesclub", "tls", "metro", "quiptic", "everyman", "dimmy", "nation", "book"]
    if small_series(_SMALL_DAYS) != want:
        print(f"FAIL small_series = {small_series(_SMALL_DAYS)} (want {want})", file=sys.stderr)
        bad += 1
    if small_series({}) != []:
        print("FAIL small_series with no history is not empty", file=sys.stderr)
        bad += 1
    # finish-off (owner 10-22): under FINISH_OFF unhinted, fewest first; none
    # left, LAST and the big ones stay out
    want = ["timesclub", "tls", "metro", "dimmy", "nation", "quiptic", "everyman"]
    if finish_off_series(_SMALL_DAYS) != want or finish_off_series({}) != []:
        print(f"FAIL finish_off_series = {finish_off_series(_SMALL_DAYS)} (want {want})",
              file=sys.stderr)
        bad += 1
    # those series lead the recent tier: after the lockout pin and a hand
    # request, before a recent cryptic, and counted in stages[9]
    frows = [_dated("cryptic-1", "2026-10-01"), _dated("tls-5", "2020-01-01"),
             _dated("tls-6", "2021-01-01"), _dated("book-7", "1990-01-01")]
    _, pinned, stages = head_of_queue(["cryptic-1", "tls-5", "tls-6", "book-7"], ["r"], frows,
                                      asked=["book-7"], finish=["tls"])
    want = ["r", "book-7", "tls-6", "tls-5", "cryptic-1"]
    if pinned != want or stages[9] != 2:
        print(f"FAIL head_of_queue finish off pins {pinned} at {stages} (want {want})",
              file=sys.stderr)
        bad += 1
    # owner 10-22: a finish-off puzzle on the failure ledger (tls-6) or without
    # answers (tls-4) is not lifted; it stays where the normal ordering puts it
    xf = frows + [_dated("tls-4", "2019-01-01")]
    xf[-1]["hasSolutions"] = False
    _, pinned, stages = head_of_queue(["cryptic-1", "tls-5", "tls-6", "book-7", "tls-4"], [], xf,
                                      finish=["tls"], tried={"tls-6"})
    if pinned[:1] != ["tls-5"] or stages[9] != 1 or "tls-4" in pinned[:1] or "tls-6" in pinned[:1]:
        print(f"FAIL head_of_queue finish off lifts {pinned} at {stages} (want tls-5 only)",
              file=sys.stderr)
        bad += 1
    # the priority series' newest answered puzzles (PRIORITY_SERIES) lead everything
    # but the lockout pin and hand requests, newest first, ahead of the finish-off
    # and recent tiers; the window is the newest N answered, annotated rows included
    mrows = [dict(_dated(f"metro-{n}", f"2026-03-{n:02d}"), series="metro", hasSolutions=True)
             for n in range(1, 6)]
    mrows[4]["annotated"] = True
    mrows[0]["hasSolutions"] = False
    orows = frows + mrows
    ids = [r["id"] for r in orows if r["id"] != "metro-5"]
    _, pinned, stages = head_of_queue(ids, ["r"], orows, asked=["book-7"], finish=["tls"])
    if priority_ids(orows, {"metro": 3}) != ["metro-5", "metro-4", "metro-3"]:
        print(f"FAIL priority_ids = {priority_ids(orows, {'metro': 3})}", file=sys.stderr)
        bad += 1
    want = ["r", "book-7", "metro-4", "metro-3", "metro-2", "tls-6", "tls-5"]
    if pinned[:7] != want or stages[10] != 3 or stages[9] != 2 or "metro-1" in pinned:
        print(f"FAIL head_of_queue priority series pins {pinned} at {stages} (want {want} first)",
              file=sys.stderr)
        bad += 1
    # the small series go right behind the cut-offs, ahead of showcase and the
    # 10 oldest, series by series, newest first inside each
    rows = [_dated("cryptic-1", "2026-01-01"), _dated("cryptic-2", "2026-01-02"),
            _dated("tls-5", "2020-01-01"), _dated("tls-6", "2021-01-01"),
            _dated("book-7", "1990-01-01")]
    _, pinned, stages = head_of_queue(["cryptic-1", "cryptic-2", "tls-5", "tls-6", "book-7"], ["r"], rows,
                                      {"cryptic-2"}, small=["tls", "book"])
    want = ["r", "tls-6", "tls-5", "book-7", "cryptic-2", "cryptic-1"]
    if pinned != want or stages[0] != 4:
        print(f"FAIL head_of_queue with small series pins {pinned} at {stages} (want {want})",
              file=sys.stderr)
        bad += 1
    # partly hinted puzzles go right behind the cut-offs, ahead of the small
    # series, fewest clues missing first (owner 10-15)
    prows = [dict(r, unannotated={"cryptic-1": 5, "book-7": 2}.get(r["id"], 0)) for r in rows]
    _, pinned, stages = head_of_queue(["cryptic-1", "cryptic-2", "tls-5", "tls-6", "book-7"], ["r"], prows,
                                      {"cryptic-2"}, small=["tls", "book"])
    want = ["r", "book-7", "cryptic-1", "tls-6", "tls-5", "cryptic-2"]
    if pinned != want or stages[4] != 0 or stages[6] != 2:  # both are tails: counted there
        print(f"FAIL head_of_queue with partly hinted pins {pinned} at {stages} (want {want})",
              file=sys.stderr)
        bad += 1
    # tails (a bag leader and its members) lead the partly hinted: a 1-missing
    # puzzle awaiting a preamble and an 11-missing one (past clue_bag.MAX_DUE) are not tails, so they
    # follow the 5-, 4- and 3-missing tails (in queue order); a pin stays ahead of all
    miss = {"cryptic-1": 11, "cryptic-2": 1, "tls-5": 5, "tls-6": 4, "book-7": 3}
    trows = [dict(r, unannotated=miss[r["id"]], awaitsPreamble=r["id"] == "cryptic-2")
             for r in rows]
    _, pinned, stages = head_of_queue(["cryptic-1", "cryptic-2", "tls-5", "tls-6", "book-7"], ["r"],
                                      trows)
    want = ["r", "book-7", "tls-6", "tls-5", "cryptic-2", "cryptic-1"]
    if pinned != want or stages[6] != 3:
        print(f"FAIL head_of_queue tails first pins {pinned} (want {want})", file=sys.stderr)
        bad += 1
    # answered first (owner 10-21): a cold solve in the pinned head drops behind
    # the whole queue; the lockout pin and a hand request stay in front
    arows = [dict(r, hasSolutions=r["id"] not in ("tls-6", "cryptic-1", "cryptic-2")) for r in rows]
    ordered, pinned, _ = head_of_queue(["cryptic-1", "cryptic-2", "tls-5", "tls-6", "book-7"], ["tls-6"],
                                       arows, small=["tls", "book"], asked=["cryptic-1"])
    if pinned[:2] != ["tls-6", "cryptic-1"] or "cryptic-2" in pinned or ordered[-1] != "cryptic-2":
        print(f"FAIL head_of_queue answered first pins {pinned}, queue {ordered}", file=sys.stderr)
        bad += 1
    # the round-robin rest too: an unpinned cold solve drops behind every
    # answered puzzle
    xrows = arows + [_dated("extra-1", "2025-01-01"), dict(_dated("extra-2", "2025-01-02"), hasSolutions=False)]
    ordered, _, _ = head_of_queue(["cryptic-1", "cryptic-2", "tls-5", "tls-6", "book-7", "extra-1", "extra-2"],
                                  ["tls-6"], xrows, small=["tls", "book"], asked=["cryptic-1"])
    cold_ids = {"cryptic-2", "extra-2"}
    if set(ordered[-2:]) != cold_ids or cold_ids & set(ordered[:-2]) or len(ordered) != 7:
        print(f"FAIL head_of_queue cold rest last: {ordered}", file=sys.stderr)
        bad += 1
    return bad


def _row(pid, day, solved=True, annotated=False, **extra):
    return {"id": pid, "series": pid.rsplit("-", 1)[0], "date": day,
            "annotated": annotated, "hasSolutions": solved, **extra}


# An id no puzzle will have, of a book with a builder: book-6039, once here, was filed, and with the corpus there unsolved() found that one.
_HELD = {"id": "book-6999", "series": "book", "year": 2004,
         "annotated": False, "hasSolutions": False}
_SCAN = [_row("times-21042", "1999-03-01", solved=False),       # an OCR scan, no answers
         _row("canberra-500", "2001-01-01", solved=False),      # a whole series filed bare
         _row("times-29600", "2026-09-01"),
         _row("times-29601", "2026-09-02", annotated=True),
         _row("times-21000", "1999-01-01", solved=False,        # mostly blank clues
              clues={"present": 10, "total": 30}),
         _row("times-20994", "1998-12-01", solved=False,        # a few answers, a few gaps
              clues={"present": 27, "total": 28})]
# (rows, annotate ledger, solve ledger, series) -> queue ids
BACKLOG_CASES = [
    # answerless puzzles a model can read are queued, round-robin, newest first,
    # a LAST lane (canberra) behind every other
    (_SCAN, (), (), (), ["times-29600", "times-21042", "times-20994", "canberra-500"]),
    # a solve that failed on these inputs stays out; an annotate failure keeps one out too
    (_SCAN, ("times-29600",), ("times-21042",), (), ["times-20994", "canberra-500"]),
    # $CT_SERIES narrows it
    (_SCAN, (), (), ("canberra",), ["canberra-500"]),
    (_SCAN[2:4], (), (), (), ["times-29600"]),
    # a puzzle whose clue says "see preamble" with no preamble is never queued
    ([_row("times-29600", "2026-09-01"), _row("times-29602", "2026-09-03", awaitsPreamble=True)],
     (), (), (), ["times-29600"]),
    # a numerical puzzle (`numeric`, every answer digits) is never queued: no
    # hint of it can be checked (wordplay.letters keeps A-Z only)
    ([_row("times-29600", "2026-09-01"), _row("listener-111", "2026-09-03", numeric=True)],
     (), (), (), ["times-29600"]),
    # a blank light on a puzzle whose answer key is a blog's write-up is a parser
    # miss, never a solve (apply_solution.check_writeup refuses it): not queued
    ([_row("times-29600", "2026-09-01"),
      _row("times-29345", "2025-09-26", solved=False, writeupKeyed=True)],
     (), (), (), ["times-29600"]),
    # a clues-only puzzle (clues_only_rows) is queued in its series' lane, here
    # book's ahead of times' (neither is in BY_DEMAND); a failed solve holds it
    # out like any other
    (_SCAN[2:4] + [_HELD], (), (), (), ["book-6999", "times-29600"]),
    (_SCAN[2:4] + [_HELD], (), ("book-6999",), (), ["times-29600"]),
]


def reannotate_self_test():
    """The shape re-annotation tier stays LAST in backlog(), behind un-hinted
    puzzles; head_of_queue pins its redo tails (a few clues due) at the head."""
    import tempfile

    import shape_queue
    bad = 0
    real = shape_queue.PATH
    rows = [_row("times-100", "2026-09-30", annotated=True),     # listed, newest of all
            _row("times-90", "2026-09-01"),
            _row("quiptic-5", "2026-08-01", annotated=True),     # listed
            _row("azed-7", "2020-01-01"),
            _row("times-95", "2026-09-15", annotated=True),      # hinted, not listed
            _row("times-99", "2026-09-29", annotated=True, unannotated=2)]
    rows[-1]["annotated"] = False                                # partly hinted
    with tempfile.TemporaryDirectory() as tmp:
        shape_queue.PATH = Path(tmp) / "shape_reannotate.json"
        shape_queue.PATH.write_text(json.dumps([
            {"id": "times-100#1a", "reason": "x"}, {"id": "quiptic-5#2d", "reason": "y"},
            {"id": "quiptic-5#3d", "reason": "z", "tried": True}]))
        try:
            got = [p["id"] for p in backlog(rows)]
            if set(got[-2:]) != {"times-100", "quiptic-5"} or set(got[:-2]) != {"times-90", "azed-7", "times-99"}:
                print(f"FAIL backlog tier = {got} (want the listed puzzles last)", file=sys.stderr)
                bad += 1
            if "times-95" in got:
                print("FAIL backlog queued a hinted puzzle that is not listed", file=sys.stderr)
                bad += 1
            shuffled = ["quiptic-5", "times-100", "azed-7", "times-90", "times-99"]
            got, pinned, _ = head_of_queue(shuffled, [], rows, tagged=["times-100"], small=["quiptic"])
            # owner 10-17: a listed puzzle with a few clues due is a redo tail, so it
            # is pinned at the head (bagged); backlog() above still queues it last.
            if sorted(got) != sorted(shuffled) or not {"times-100", "quiptic-5"} <= set(pinned):
                print(f"FAIL head_of_queue tier = {got}, pinned {pinned} (the listed redo tails are pinned)",
                      file=sys.stderr)
                bad += 1
            # owner 12-04: the redo puzzles lead, the partly hinted
            # (merely missing) times-99 follows them
            if set(pinned[:2]) != {"times-100", "quiptic-5"} or pinned[2:3] != ["times-99"]:
                print(f"FAIL redo tails not first: {pinned}", file=sys.stderr)
                bad += 1
            # a lockout's pin still resumes first
            if head_of_queue(shuffled, ["times-100"], rows)[1][:1] != ["times-100"]:
                print("FAIL a lockout-pinned listed puzzle did not resume first", file=sys.stderr)
                bad += 1
        finally:
            shape_queue.PATH = real
    return bad


def redo_pin_self_test():
    """redo_first: the redo puzzles, tails or not, go right after the
    cut-offs and requests."""
    import shape_queue
    real = shape_queue.PATH
    import tempfile
    bad = 0
    rows = ([_row(f"n-{i}", "2026-01-01") for i in range(12)]
            + [_row(f"s-{i}", "2026-01-01", annotated=True) for i in range(3)])
    rows[-1]["clues"] = {"present": 27, "total": 28}    # s-2 is no bag tail
    rows.append(dict(_row("s-9", "2026-01-01", annotated=True), style=True))
    ordered = [f"n-{i}" for i in range(12)] + [f"s-{i}" for i in range(3)] + ["s-9"]
    with tempfile.TemporaryDirectory() as tmp:
        shape_queue.PATH = Path(tmp) / "shape_reannotate.json"
        shape_queue.PATH.write_text(json.dumps(
            [{"id": f"s-{i}#1a", "reason": "x"} for i in (0, 1, 2, 9)]))
        try:
            # owner 12-04: redo puzzles, tails or not, follow the lockout pin and
            # the request and lead every new hint; a `style` one stays out
            _, pinned, stages = head_of_queue(ordered, ["n-5"], rows, asked=["n-7"])
            if pinned[:5] != ["n-5", "n-7", "s-0", "s-1", "s-2"] or stages[8] != 3 \
                    or "s-9" in pinned:
                print(f"FAIL redo puzzles not pinned right after the requests: {pinned} at {stages}",
                      file=sys.stderr)
                bad += 1
        finally:
            shape_queue.PATH = real
    return bad


def unsolved_copies_self_test():
    """An unsolved puzzle of puzzles/ whose clues are a held puzzle's is not queued
    (book-19039, solved cold and refused as a copy of book-23195); of two unsolved
    copies the smaller id stays queued, a rerun with clues reworded stays, and a copy of an unsolved puzzle nothing
    will solve (not cold-solvable) stays too."""
    from clue_index import ClueIndex

    def clues(tag):
        return [f"Clue {n} of the {tag} puzzle" for n in range(8)]

    puzzles = {"times-1": clues("a"), "book-2": clues("a"),        # book-2 copies a solved puzzle
               "book-10": clues("b"), "book-11": clues("b"),       # two unsolved copies
               "book-20": clues("c"), "book-21": clues("c"),       # book-20 is not cold-solvable
               "book-30": clues("d"),                              # no copy
               "times-5": clues("e"),                              # a rerun, three clues reworded
               "book-40": clues("e")[:5] + [f"Quite another wording, number {n}" for n in range(3)]}
    index = ClueIndex()
    for pid, texts in puzzles.items():
        index.add(pid, {"entries": [{"clue": t} for t in texts]})
    rows = [_row(pid, "2001-01-01", annotated=True) for pid in ("times-1", "times-5")] + [
        _row(pid, "2002-01-01", solved=False,
             **({"clues": {"present": 1, "total": 8}} if pid == "book-20" else {}))
        for pid in puzzles if pid not in ("times-1", "times-5")]
    read = lambda pid: {"id": pid, "entries": [{"clue": {"text": t}} for t in puzzles[pid]]}
    todo = backlog(rows)
    got = sorted(p["id"] for p in without_copies(todo, rows, index, read))
    want = ["book-10", "book-21", "book-30", "book-40"]
    if got != want:
        print(f"FAIL without_copies = {got} (want {want}): a copy of a held puzzle is paid "
              "for and refused, or two unsolved copies skip each other", file=sys.stderr)
        return 1
    opened = []
    got = sorted(p["id"] for p in without_copies(todo, rows, index, lambda pid: opened.append(pid) or read(pid),
                                                 known={"book-11", "book-30"}))
    if got != ["book-10", "book-11", "book-21", "book-30", "book-40"] or {"book-11", "book-30"} & set(opened):
        print(f"FAIL without_copies with two ids queued already = {got}, opened {opened}: neither is opened "
              "or judged again, and the rest are judged as before", file=sys.stderr)
        return 1
    return 0


def backlog_self_test():
    bad = clues_only_self_test() + unsolved_copies_self_test()
    for rows, annotate, solve, only, want in BACKLOG_CASES:
        got = [p["id"] for p in backlog(rows, annotate, solve, only)]
        if got != want:
            print(f"FAIL backlog(ledgers {annotate}, {solve}, series {only}) = {got} "
                  f"(want {want})", file=sys.stderr)
            bad += 1
    # extend_archive's queue depth: cold solves and clues-only rows count, the ledgers hold out.
    got = [p["id"] for p in queued_now(_SCAN, {"annotate": ["times-29600"], "solve": ["times-21042"]},
                                       held=[_HELD])]
    want = ["times-20994", "book-6999", "canberra-500"]
    if not os.environ.get("CT_SERIES") and sorted(got) != sorted(want):
        print(f"FAIL queued_now = {got} (want {want})", file=sys.stderr)
        bad += 1
    return bad


def clues_only_self_test():
    """A file in clues_only/ a builder can promote is a queue row, unsolved,
    and sorts by its year among its series' indexed puzzles rather than at the
    back. One whose grid kind has no builder (a Listener book's barred grid) is
    no row at all: its solve could never be promoted."""
    import tempfile

    global INDEX
    bad = 0
    real = INDEX
    with tempfile.TemporaryDirectory() as tmp:
        INDEX = Path(tmp) / "puzzles" / "index.json"
        try:
            (Path(tmp) / "clues_only" / "book").mkdir(parents=True)
            for pid, year in (("book-6999", 2004), ("book-31039", 2002)):
                (Path(tmp) / "clues_only" / "book" / f"{pid}.json").write_text(json.dumps(
                    {"id": pid, "number": int(pid.split("-")[1]), "series": "book",
                     "year": year, "source": {"acquiredBy": "tools/acquire_book.py"},
                     "clues": {"across": [], "down": []}}))
            if clues_only_rows() != [_HELD]:
                print(f"FAIL clues_only_rows = {clues_only_rows()} (want [{_HELD}]: "
                      f"the barred book-31039 has no builder and stays out)",
                      file=sys.stderr)
                bad += 1
            if clues_only_rows({"book-6999"}):
                print(f"FAIL clues_only_rows(filed=book-6999) = {clues_only_rows({'book-6999'})}: a "
                      "puzzle both filed and held would be queued twice (10-16: 40 nation ids), "
                      "and the burn's re-plan discarded", file=sys.stderr)
                bad += 1
            if not unsolved("book-6999"):
                print("FAIL unsolved(a clues-only id) is False: the burn would annotate "
                      "a puzzle with no grid", file=sys.stderr)
                bad += 1
            rows = [_row("book-1001", None, year=1990)] + clues_only_rows()
            got = newest_first(["book-1001", "book-6999"], rows)
            if got != ["book-6999", "book-1001"]:
                print(f"FAIL newest_first with a clues-only row = {got}", file=sys.stderr)
                bad += 1
            # A held puzzle whose clues another puzzle holds is a copy: not queued, file kept.
            from clue_index import ClueIndex
            texts = [f"Clue number {n} of the reprinted puzzle" for n in range(8)]
            (Path(tmp) / "clues_only" / "book" / "book-6040.json").write_text(json.dumps(
                {"id": "book-6040", "number": 6040, "series": "book", "year": 2004,
                 "source": {"acquiredBy": "tools/acquire_book.py"},
                 "clues": {"across": [{"clue": {"text": t}} for t in texts[:4]],
                           "down": [{"clue": {"text": t}} for t in texts[4:]]}}))
            held = ClueIndex()
            held.add("times-1", {"entries": [{"clue": t} for t in texts]})
            ids = [r["id"] for r in clues_only_rows(index=held)]
            if ids != ["book-6999"] or len(clues_only_rows()) != 2:
                print(f"FAIL clues_only_rows(index) = {ids}: a copy of a held puzzle "
                      "(times-1) is queued, and its solve would be refused at filing",
                      file=sys.stderr)
                bad += 1
        finally:
            INDEX = real
    return bad


# (queue, pinned, {id: notable tags}) -> pinned after promote()
TAG_CASES = [
    (["a", "b", "c"], [], {"c": ["special-rules"]}, ["c"]),
    # queue order among the tagged, behind what was already pinned
    (["a", "b", "c", "d"], ["r"], {"d": ["unclued"], "b": ["triple-pangram"]}, ["r", "b", "d"]),
    # pinned once, not twice
    (["a", "b"], ["b"], {"b": ["alphabetical"]}, ["b"]),
    # a tagged puzzle not in the queue (already annotated) is not queued
    (["a"], [], {"z": ["asymmetric"]}, []),
]


def best_effort_self_test():
    """best_effort(): a cold cache's stop gives `empty`, fn runs under its
    share of the time left, and CT_DEADLINE is the caller's again after."""
    import budget
    bad = 0
    saved = os.environ.get("CT_DEADLINE")
    os.environ["CT_DEADLINE"] = str(time.time() + 100)
    try:
        def cold():
            raise budget.Stopped(0)
        if best_effort("t", cold, "empty", 0.5) != "empty":
            print("FAIL best_effort: a stopped fn did not give `empty`; a cold cache "
                  "would sink the whole re-plan", file=sys.stderr)
            bad += 1

        def gone():
            raise FileNotFoundError(2, "No such file or directory", "puzzles/x.json")
        if best_effort("t", gone, "empty", 0.5) != "empty":
            print("FAIL best_effort: a puzzle file gone mid-read did not give `empty`", file=sys.stderr)
            bad += 1
        whole = os.environ["CT_DEADLINE"]
        got = best_effort("t", budget.left, None, 0.5)
        if not (got is not None and 40 < got <= 50 and os.environ["CT_DEADLINE"] == whole):
            print(f"FAIL best_effort: fn saw {got}s left (want ~50 of 100) or CT_DEADLINE "
                  f"was not restored ({os.environ['CT_DEADLINE']} vs {whole})", file=sys.stderr)
            bad += 1
    finally:
        if saved is None:
            os.environ.pop("CT_DEADLINE", None)
        else:
            os.environ["CT_DEADLINE"] = saved
    return bad


def tag_self_test():
    """promote()'s cases, and tagged_puzzles() reading tags off an index:
    common tags dropped, unlisted rows read, a missing index read as none."""
    import tempfile
    bad = 0
    for queue, pinned, tagged, want in TAG_CASES:
        got = promote(queue, list(pinned), tagged)
        if got != want:
            print(f"FAIL promote({queue}, {pinned}, {tagged}) = {got} (want {want})", file=sys.stderr)
            bad += 1
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "index.json")
        path.write_text(json.dumps({"puzzles": [
            {"id": "p", "tags": ["pangram"]}, {"id": "b", "tags": ["barred"]},
            {"id": "d", "tags": ["double-pangram", "barred"]}, {"id": "n"}],
            "unlisted": [{"id": "u", "tags": ["unclued"]}]}))
        got = tagged_puzzles(path)
        want = {"d": ["double-pangram"], "u": ["unclued"]}
        if got != want:
            print(f"FAIL tagged_puzzles = {got} (want {want})", file=sys.stderr)
            bad += 1
        if tagged_puzzles(Path(tmp, "missing.json")) != {}:
            print("FAIL tagged_puzzles of a missing index is not empty", file=sys.stderr)
            bad += 1
    return bad


def tree_self_test():
    """The burn's CPU is every process under the topmost prereset_backfill.sh,
    and only those; busy ticks leave out idle and iowait."""
    bad = 0
    sh = b"/bin/bash\0tools/prereset_backfill.sh\0"
    table = {1: (0, b"init", 1000), 10: (1, b"plugin-run.py", 5),
             11: (10, sh, 100), 12: (11, sh, 20),            # a subshell of it
             13: (12, b"claude\0-p\0", 300), 14: (13, b"node", 7),
             20: (1, b"claude\0--output-format\0", 900)}   # the bridge
    if burn_ticks(table) != 427:
        print(f"FAIL burn_ticks = {burn_ticks(table)} (want 427)", file=sys.stderr)
        bad += 1
    if busy_ticks("cpu  10 20 30 400 50 6 7 8 0 0\ncpu0 1\n") != 81:
        print(f"FAIL busy_ticks = {busy_ticks('cpu  10 20 30 400 50 6 7 8')} (want 81)",
              file=sys.stderr)
        bad += 1
    return bad


def cover_self_test(covers):
    """covers' cases, and the key both sides of the match are spelled in."""
    import indicator_cover
    from indicator_keys import indicator_key
    bad = 0
    for queue, pairs_of, weight, pinned, want in covers:
        got, _ = indicator_cover.order(queue, pairs_of, weight, pinned)
        if got != want:
            print(f"FAIL cover {queue} with {pairs_of}: {got} (want {want})", file=sys.stderr)
            bad += 1
    # indicators.json keys "upside-down" as one word; so must the lookup
    for phrase, want in [("upside-down", "UPSIDEDOWN"), ("So-called", "SOCALLED"),
                         ("it’s off", "ITS OFF")]:
        if indicator_key(phrase) != want:
            print(f"FAIL indicator_key({phrase!r}) = {indicator_key(phrase)!r} (want {want!r})",
                  file=sys.stderr)
            bad += 1
    return bad


# Tags too common to jump the queue on. A plain pangram is about one puzzle in
# thirty and "barred" is every Mephisto: promoting either would have the burn do
# little else. Every other tag is rare, and its puzzles are the ones a
# solver goes looking for.
COMMON_TAGS = {"pangram", "barred"}
INDEX = REPO / "puzzles" / "index.json"


_INDEXES = {}


def read_index(index_path=INDEX):
    """The index at index_path, read once a process; {} when there is none."""
    key = str(index_path)
    if key not in _INDEXES:
        try:
            _INDEXES[key] = json.loads(Path(index_path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _INDEXES[key] = {}
    return _INDEXES[key]


def index_rows(index_path=INDEX):
    index = read_index(index_path)
    return index.get("puzzles", []) + index.get("unlisted", [])


def index_rows_of(ids, index_path=None):
    """{id: its index row} for `ids` alone, the rest of the index unread (index_store)."""
    import index_store
    return index_store.rows_of(INDEX if index_path is None else index_path, ids)


def tagged_puzzles(index_path=INDEX):
    """{id: its tags outside COMMON_TAGS} from the index, which the burn
    rebuilds as it starts, so a puzzle tagged since is promoted on the next run.
    Empty when there is no index to read."""
    out = {}
    for row in index_rows(index_path):
        notable = [t for t in row.get("tags", ()) if t not in COMMON_TAGS]
        if notable:
            out[row["id"]] = notable
    return out


def showcase_wanted(index_path=INDEX):
    """The unannotated puzzles /showcase/ would pick (tools/showcase.py), which
    shows only annotated ones: a reader opens a pick to solve it with hints.
    Empty when there is no index to read."""
    index = read_index(index_path)
    if not index:
        return set()
    import showcase
    return set(showcase.wanted(showcase.corpus_facts(index)))


def first_issues(queue, pinned):
    """pinned, then the queue's series-first puzzles in queue order: a
    series' No 1 is a special puzzle."""
    taken = set(pinned)
    return pinned + [pid for pid in queue if series.is_first_issue(pid) and pid not in taken]


def promote(queue, pinned, tagged):
    """pinned, then the queue's tagged puzzles in queue order: the new pinned."""
    taken = set(pinned)
    return pinned + [pid for pid in queue if pid in tagged and pid not in taken]


# How many of each series' oldest puzzles go ahead of the rest of the queue.
# Old puzzles are
# interesting; a few per series reach every paper's oldest without the burn
# doing little else.
OLDEST_PER_SERIES = 10


def oldest_per_series(queue, pinned, rows, n=OLDEST_PER_SERIES):
    """pinned, then the queued ones among each series' n oldest puzzles the
    burn can take (rows annotated, answered or cold-solvable, dated by
    series.puzzle_day), oldest first. The n are picked from the whole index,
    annotated rows included, so annotating them does not pull the next oldest
    up: a set picked from the queue alone slides, and walks every series
    oldest-first."""
    from fetch_puzzle import cold_solvable
    lanes = {}
    for r in rows:
        day = series.puzzle_day(r)
        if day and (r.get("annotated") or r.get("hasSolutions") or cold_solvable(r)):
            lanes.setdefault(r["series"], []).append((day, r["id"]))
    oldest = sorted(x for lane in lanes.values() for x in sorted(lane)[:n])
    queued = set(queue)
    taken = set(pinned)
    return pinned + [pid for _, pid in oldest if pid in queued and pid not in taken]


# Series order within a round, so a window cut short by a lockout has spent
# itself on the papers people search for most. This ranks SERIES, never
# puzzles: every entry in a round is already its own lane's newest gap. A series
# missing from this list still runs; it just goes at the back of each cycle.
BY_DEMAND = ["everyman", "indysunday", "quiptic", "cryptic", "independent"]
# Lanes run after every other lane is empty, not in the round-robin. Canberra's
# 1967-85 puzzles are London Times reprints whose originals Gale is filing (a
# match renames the reprint to times-N), so solving the reprint first buys the
# puzzle twice. Its 1986-95 Guardian reprints go last with it (owner 10-11).
LAST = ["canberra"]


def row_hold(row):
    """Why the index row alone keeps an unhinted puzzle out of the queue, None when it does not. backlog() leaves
    out exactly these, and print_backlog names them with this reason."""
    from fetch_puzzle import cold_solvable
    if not series.is_cryptic(row["series"]):
        return "not a cryptic series"
    if row.get("numeric"):
        return "numerical, parked"
    if row.get("awaitsPreamble"):
        return "awaits its preamble (puzzle_integrity.awaits_preamble)"
    if row.get("hasSolutions") or row.get("modelPartial") or cold_solvable(row):
        return None
    if row.get("writeupKeyed"):
        return "keyed by a blog whose answers were not all read (provenance.writeup_keyed): mend the reader"
    return "too few of its clues are held to solve it (fetch_puzzle.cold_solvable)"


def rejudged(rows, read=None):
    """`rows`, each unhinted one that row_hold keeps out read again off its file by the code as it is now. The index
    is built once, at the burn's start, and fresh_rows reads only files written since, so a hold ended by a change of
    CODE went on for the whole run (12-25: times-15043 and times-22214, "see instructions" in a sentence no longer a
    pointer to a preamble, waited on). They are under a hundred, off the row cache. `read(ids)`: {id: row}."""
    held = [r["id"] for r in rows if not r["annotated"] and row_hold(r)]
    if not held:
        return rows
    now = (read or rows_now)(held)
    return [now.get(r["id"], r) for r in rows]


def rows_now(ids):
    """{id: the index row of its file} for the `ids` with a file in the index's own tree."""
    import puzzle_paths
    with puzzle_paths.listed_once():
        files = [puzzle_paths.find_listed(i) for i in ids]
    tree = Path(INDEX).resolve().parent
    return {r["id"]: r for r in read_rows([f for f in files if f and tree in Path(f).resolve().parents])}


def backlog(rows, annotate_blocked=(), solve_blocked=(), only=(), index=None, known=frozenset(), copies=None):
    """The burn's queue: every un-annotated row, round-robin across the series,
    newest first inside each one.

    A row without all its answers is in it too, when a model can read enough
    of its clues to solve it cold (fetch_puzzle.cold_solvable) and that solve
    has not failed on these inputs: the burn solves it, then annotates it. The
    clues are the only thing a puzzle must come with; its answers are derived.
    A row that awaits its preamble (puzzle_integrity.awaits_preamble) is left
    out: its "see preamble" clue cannot be explained without one.
    A row the solve or annotate ledger (tools/failed_inputs.py) holds out is
    left out: selection is by date, so a puzzle that fails is otherwise the
    newest gap again at every checkpoint, bought from scratch each time.

    Newest first, and nothing else, inside a lane. Recency is the only property
    of a puzzle that predicts whether anyone will look for it: 79% of the site's
    search impressions land on the two most recent publication months. Measured
    demand must NOT be a key: impressions accumulate with age, so sorting by it
    walks the queue backwards. Not by number either: each paper numbers from its
    own 1, so a number sort is a series sort in disguise.

    Round-robin, not one flat date sort, because a flat sort runs the whole of
    the deepest paper's recent archive before the shallowest paper's newest gap.
    This way every series' newest gap is reached within the pool's first round.

    A book puzzle holds a `year` rather than a `date`, and a cyclops puzzle not
    yet dated off its neighbours holds neither, so puzzle_day() makes the key a
    day; undated sorts last inside its lane and never raises. only, when given,
    narrows the queue to those series keys. With the clue `index`, a row to be
    solved cold whose clues are a held puzzle's is left out (without_copies),
    but one of `known` (queued_already()), judged when it was queued. A dict
    passed as `copies` is given {id left out as a copy: the puzzle it copies}."""
    annotate_blocked, solve_blocked, only = set(annotate_blocked), set(solve_blocked), set(only)
    todo = [p for p in rows
            if not p["annotated"] and p["id"] not in annotate_blocked and not row_hold(p)
            and (p.get("hasSolutions") or p.get("modelPartial") or p["id"] not in solve_blocked)
            and (not only or p["series"] in only)]
    import puzzle_paths
    with puzzle_paths.listed_once():   # it reads each cold solve's file: one listing a series, not one an id
        todo = without_copies(todo, rows, index, known=known, copies=copies)
    todo = without_reprint_twins(todo, copies)
    return round_robin(todo) + reannotate_tier(rows, annotate_blocked, only, {p["id"] for p in todo})


def queued_now(rows, held_out=None, held=None):
    """backlog() off the index `rows` as they stand, for a caller that needs the
    queue's depth and not the run's plan (tools/extend_archive.py): the clues-only
    puzzles and the two failure ledgers as print_backlog takes them, without the
    holds that wait on a re-read or cost a pass over the corpus (scan requests,
    copies, clue_cutoff), so it can read a little deeper than the plan.
    held_out ({"annotate": ids, "solve": ids}) and held (clues-only rows) are for
    the tests."""
    if held_out is None:
        import failed_inputs
        held_out = failed_inputs.skipped_all(failed_inputs.load())
    if held is None:
        held = clues_only_rows({r["id"] for r in rows})
    return backlog(rows + held, held_out["annotate"], held_out["solve"],
                   os.environ.get("CT_SERIES", "").split())


def without_copies(todo, rows, index=None, read=None, known=frozenset(), copies=None):
    """`todo` less the puzzles of puzzles/ whose cold solve would be paid for and
    then refused: they have no answers and their clues are a held puzzle's
    (clues_only.copy_of, as clues_only_rows leaves out a clues-only record).
    book-19039 (26 of 32 clues are book-23195's) was solved cold, then refused
    at filing as a near-duplicate. The file stays, and where one of the two is a
    book it takes the other's answers (tools/carry_reprint_answers.py --unsolved,
    the nightly's solutions unit), which queues it as an answered puzzle.
    A match counts as the original when it holds answers or hints (or is not an
    index row), or is itself a cold solve in `todo` that sorts first (a newspaper id before a book's, which
    fetch_puzzle.unsolved_book_yields lets give way; then the smaller id): of two
    unsolved copies one is solved, the other then refused as the copy. A match
    that is unsolved and not queued (blocked, unreadable) holds no original.
    No `index`, no check, nor of an id in `known`. `read(id)` is the puzzle of an id, None where it has
    no file (a clues-only row, already judged by clues_only_rows)."""
    if index is None:
        return todo
    import clues_only
    read = read or read_listed
    by_id = {r["id"]: r for r in rows}
    cold = {p["id"] for p in todo if not p.get("hasSolutions") and not p.get("modelPartial")}
    kept = []
    for p in todo:
        pid = p["id"]
        puzzle = read(pid) if pid in cold and pid not in known else None
        if puzzle is None:
            kept.append(p)
            continue

        def original(other, pid=pid):
            row = by_id.get(other)
            if row is None or row.get("hasSolutions") or row.get("annotated") or row.get("modelPartial"):
                return True
            return other in cold and copy_rank(other) < copy_rank(pid)
        copy = clues_only.copy_of(puzzle, index, original)
        if not copy:
            kept.append(p)
        elif copies is not None:
            copies[pid] = copy[0]
    return kept


def copy_rank(pid):
    """Which of two unsolved copies of one puzzle is solved: the smaller rank,
    a newspaper id before a book's, then the smaller id."""
    return (pid.startswith("book-"), pid)


def without_reprint_twins(todo, copies=None):
    """`todo` less each cold-solve row whose known reprint partner (clue_index.REPRINTS)
    is a cold solve in `todo` that ranks first (copy_rank): of a pair both unsolved
    only one is solved, and tools/carry_reprint_answers.py gives the other its
    answers when that one is filed (puzzle_worker.sh worker_carry), so the
    newspaper's copy is solved and the book's takes them. A row whose partner is
    not queued stays."""
    import clue_index
    cold = {p["id"] for p in todo if not p.get("hasSolutions") and not p.get("modelPartial")}
    partners = {}
    for pair in clue_index.REPRINTS:
        a, b = sorted(pair)
        partners.setdefault(a, set()).add(b)
        partners.setdefault(b, set()).add(a)
    kept = []
    for p in todo:
        pid = p["id"]
        first = min((o for o in partners.get(pid, ()) if o in cold), key=copy_rank, default=None)
        if pid not in cold or first is None or copy_rank(first) > copy_rank(pid):
            kept.append(p)
        elif copies is not None:
            copies[pid] = first
    return kept


def left_out(rows, queued, reasons):
    """{reason: [each unhinted puzzle of `rows` it keeps out of `queued`, with its own detail]}: every one, under the
    first of `reasons` that has it, [(reason, ids or {id: detail})] in order; row_hold's own reasons come first. One no
    reason has is under UNNAMED, a filter that does not say what it drops: until 12-25 eleven puzzles sat out so."""
    out = {}
    for r in rows:
        pid = r["id"]
        if r["annotated"] or pid in queued:
            continue
        why, detail = row_hold(r), None
        if why is None:
            why, got = next(((name, ids) for name, ids in reasons if pid in ids), (UNNAMED, ()))
            detail = got[pid] if isinstance(got, dict) else None
        out.setdefault(why, []).append(f"{pid} ({detail})" if detail else pid)
    return out


UNNAMED = "NO REASON NAMED (a filter of prereset_plan.backlog that left_out is not told of)"


def print_left_out(held):
    """left_out()'s lines, each with all its ids, on stderr (the burn's log), and in $CT_PLAN_HELD (a file) where the
    caller drops the rest of stderr (a re-plan)."""
    lines = [f"  left out, {why} ({len(ids)}): {' '.join(sorted(ids))}"
             for why, ids in sorted(held.items(), key=lambda kv: (-len(kv[1]), kv[0]))]
    print("\n".join(lines), file=sys.stderr)
    if path := os.environ.get("CT_PLAN_HELD"):
        Path(path).write_text("".join(f"{ln}\n" for ln in lines), encoding="utf-8")


def left_out_self_test():
    bad = 0
    row = {"series": "times", "annotated": False, "hasSolutions": True}
    rows = [{**row, "id": "times-1"}, {**row, "id": "times-2", "awaitsPreamble": True}, {**row, "id": "times-3"},
            {**row, "id": "times-4", "hasSolutions": False}, {**row, "id": "times-5"}, {**row, "id": "times-6"},
            {**row, "id": "times-7", "annotated": True},
            {**row, "id": "times-8", "hasSolutions": False, "writeupKeyed": True}]
    got = left_out(rows, {"times-1"}, [("reread", {"times-3"}), ("copy", {"times-4": "book-1", "times-3": "late"}),
                                       ("cut", {"times-5": "8-down"})])
    want = {row_hold(rows[1]): ["times-2"], "reread": ["times-3"], "copy": ["times-4 (book-1)"],
            "cut": ["times-5 (8-down)"], UNNAMED: ["times-6"], row_hold(rows[7]): ["times-8"]}
    if got != want:
        print(f"FAIL left_out = {got}, want {want}", file=sys.stderr)
        bad += 1
    # what the row holds is what backlog() leaves out, and a hold the code has ended since the index is ended here
    if {r["id"] for r in backlog(rows)} != {r["id"] for r in rows if not r["annotated"] and not row_hold(r)}:
        print("FAIL backlog and row_hold leave out different puzzles", file=sys.stderr)
        bad += 1
    asked = []

    def read(ids):
        asked.extend(ids)
        return {"times-2": {**row, "id": "times-2"}}
    now = {r["id"]: row_hold(r) for r in rejudged(rows, read)}
    if asked != ["times-2", "times-8"] or now["times-2"] or not now["times-8"]:
        print(f"FAIL rejudged: re-read {asked}, times-2 {now['times-2']}, times-8 {now['times-8']}", file=sys.stderr)
        bad += 1
    copies = {}
    pair = [{**row, "id": i, "hasSolutions": False} for i in ("book-43065", "sundaytimes-2520")]
    if [p["id"] for p in without_reprint_twins(pair, copies)] != ["sundaytimes-2520"] or copies != {
            "book-43065": "sundaytimes-2520"}:
        print(f"FAIL without_reprint_twins names {copies}", file=sys.stderr)
        bad += 1
    return bad


def read_listed(pid):
    """The puzzle file of `pid` read, None when it is not held or not readable."""
    from fetch_puzzle import read_puzzle_file
    from puzzle_paths import find_listed
    path = find_listed(pid)
    try:
        return read_puzzle_file(path) if path else None
    except (OSError, SystemExit):
        return None


def reannotate_tier(rows, annotate_blocked=(), only=(), taken=()):
    """The LAST tier of the queue: the hinted puzzles holding a clue on the shape
    re-annotation list (tools/shape_queue.py), round-robin like the rest. They
    already show a hint, so every un-hinted puzzle and every partly hinted one
    goes ahead of them; newest_first keeps them behind, whatever order they
    come in."""
    import shape_queue
    ids = shape_queue.puzzle_ids()
    return round_robin([p for p in rows if p["id"] in ids and p["annotated"] and p["id"] not in taken
                        and p["id"] not in annotate_blocked and not p.get("style")
                        and not p.get("awaitsPreamble") and not p.get("numeric")
                        and series.is_cryptic(p["series"])
                        and (not only or p["series"] in only)])


def misread_lights(puzzle):
    """The entry ids of `puzzle` a re-read of its scan is about: each clue a source_clue_wrong row
    corrects (the "printedClue" requests) and each that looks cut short (the "clueCutShort" ones)."""
    import clue_cutoff
    import sharded_table
    pid = puzzle["id"]
    shard = sharded_table.folder("source_clue_wrong") / f"{sharded_table.shard_of(pid)}.json"
    rows = json.loads(shard.read_text(encoding="utf-8")) if shard.is_file() else {}
    corrected = {k.partition("/")[2] for k in rows if k.partition("/")[0] == pid} - clue_cutoff.read_from_page(puzzle)
    return corrected | set(clue_cutoff.suspects(puzzle))


#: More clues in doubt than this and the puzzle waits whole for its re-read: a page read wrong, not a clue.
DOUBTS_MOST = 3


def doubt_holds(why):
    """Whether clue_cutoff.gate's finding on an answered puzzle keeps the whole puzzle waiting: no re-read can mend it
    ("*"), or more than DOUBTS_MOST clues are in doubt. One or two are not: the run withholds a clue it cannot
    annotate (annotate_prompt.md) and hints the rest, and a withheld clue is due again by itself once its text
    changes. Until 12-10 one was enough: 1,250 answered puzzles waited since 12-01, most for a sound clue
    ("e.g.", "Mr", "au revoir", a speck read as a closing dash)."""
    return "*" in why or len(why) > DOUBTS_MOST


def clue_doubts(requests, rows):
    """The unhinted puzzles with every answer whose open re-reads are all about a clue's text: hinted now
    (doubt_holds), not once the scan is read again."""
    other = {r["id"] for r in requests if not set(r["why"]) <= {"printedClue", "clueCutShort"}}
    asked = {r["id"] for r in requests} - other
    return {r["id"] for r in rows if r["id"] in asked and r.get("hasSolutions") and not r["annotated"]}


def clue_doubts_self_test():
    bad = 0
    row = {"annotated": False, "hasSolutions": True}
    rows = [{**row, "id": "cut"}, {**row, "id": "mend"}, {**row, "id": "other"}, {**row, "id": "unasked"},
            {**row, "id": "cold", "hasSolutions": False}, {**row, "id": "hinted", "annotated": True}]
    asks = [{"id": "cut", "why": ["clueCutShort"]}, {"id": "mend", "why": ["printedClue"]},
            {"id": "other", "why": ["clueCutShort"]}, {"id": "other", "why": ["lostClue"]},
            {"id": "cold", "why": ["clueCutShort"]}, {"id": "hinted", "why": ["printedClue"]}]
    got = clue_doubts(asks, rows)
    if got != {"cut", "mend"}:
        print(f"FAIL clue_doubts = {sorted(got)}, want cut and mend", file=sys.stderr)
        bad += 1
    for why, want in (({"1-across": "x"}, False), ({f"{n}-down": "x" for n in range(DOUBTS_MOST)}, False),
                      ({f"{n}-down": "x" for n in range(DOUBTS_MOST + 1)}, True), ({"*": "unfixable"}, True)):
        if doubt_holds(why) is not want:
            print(f"FAIL doubt_holds({why}) is not {want}", file=sys.stderr)
            bad += 1
    return bad


def queued_already():
    """The ids of $CT_PLAN_QUEUED (a file, one a line): what the burn's queue holds or runs already. A
    re-plan's --backlog only adds to that queue, so what it would say of these is thrown away, and the
    stages that open each puzzle's file leave them out: ~9,700 of them, minutes of a loaded machine
    (12-23). Empty at a burn's start, when all are judged."""
    path = os.environ.get("CT_PLAN_QUEUED")
    return frozenset(Path(path).read_text(encoding="utf-8").split()) if path else frozenset()


def redo_apart(requests, rows, lights=misread_lights, known=frozenset()):
    """The redo and partly hinted puzzles that need not wait for a re-read of their scan: a redo writes only the clues
    it owes, so it waits when one of those (or a light linked to it) is in doubt, not when another
    clue of the puzzle is. A re-read asked for any other reason (`requests`) may be about any clue,
    and holds its puzzle. 12-05: 16 of the 39 hints due a redo waited on a clue that was not theirs.

    Of the requested puzzles only those `rows` (fresh_rows) has a clue to hint in are read: backlog() takes a fully
    hinted puzzle off the redo list alone (reannotate_tier), whose puzzles are all read here, so no answer about
    another one changes the queue. Reading every one asked for was ~25,000 files that cannot be queued, minutes
    of a re-plan on a busy disk (12-23: each re-plan ran out its limit). Nor is one of `known` (queued_already())."""
    import annotate_check
    import puzzle_paths
    import shape_queue
    held = {r["id"] for r in requests if not set(r["why"]) <= {"printedClue", "clueCutShort"}}
    out = set()
    # A partly hinted puzzle owes only its blank clues too (12-09: independent-2682 12A, whose hint a
    # reread of the answer dropped, sat blank behind a re-read of another clue): so a request's puzzle
    # is looked at as well. One with no hint at all is "None: the run takes the whole puzzle" below.
    owing = {r["id"] for r in rows if not r["annotated"]}
    with puzzle_paths.listed_once():   # each series listed once, not its year folders stat'd again an id
        for pid in (shape_queue.puzzle_ids() | ({r["id"] for r in requests} & owing)) - held - known:
            try:
                puzzle = json.loads(puzzle_paths.find_listed(pid).read_text(encoding="utf-8"))
                due = annotate_check.to_write(puzzle, None)
            except (AttributeError, KeyError, TypeError, OSError, ValueError, SystemExit):
                continue
            if not due:     # None: the run takes the whole puzzle
                continue
            groups = {f"{e['number']}-{e['direction']}": e.get("group") or () for e in puzzle["entries"]}
            if not {x for d in due for x in (d, *groups.get(d, ()))} & lights(puzzle):
                out.add(pid)
    return out


def round_robin(rows):
    """rows round-robin across their series, BY_DEMAND's first, newest first
    inside each series; undated last in its lane; LAST's lanes after all of it,
    and after those the puzzles that are not cryptics (`style`,
    tools/puzzle_style.py), newest first: the ladder has least to teach there."""
    from datetime import date
    straight = sorted((p for p in rows if p.get("style")),
                      key=lambda p: series.puzzle_day(p) or date.min, reverse=True)
    lanes = {}
    for p in rows:
        if p.get("style"):
            continue
        lanes.setdefault(p["series"], []).append(p)
    for lane in lanes.values():
        lane.sort(key=lambda p: series.puzzle_day(p) or date.min, reverse=True)
    cycle = sorted((s for s in lanes if s not in LAST),
                   key=lambda s: (BY_DEMAND.index(s) if s in BY_DEMAND else len(BY_DEMAND), s))
    return [lanes[s][i]
            for i in range(max((len(lanes[s]) for s in cycle), default=0))
            for s in cycle if i < len(lanes[s])] + [p for s in LAST for p in lanes.get(s, [])] + straight


def held_dir():
    """The clues_only/ of the tree INDEX belongs to: the queue reads one corpus."""
    return INDEX.parent.parent / "clues_only"


def _held_row(record):
    """The queue row for a held record a builder can promote, else None."""
    import clues_only
    if not clues_only.cold_solvable(record):
        return None
    row = {"id": record["id"], "series": record["series"],
           "annotated": False, "hasSolutions": False}
    row.update({k: record[k] for k in ("year", "date") if k in record})
    return row


def held_rows_cached(root, cache_path=None):
    """[row] for every promotable clues-only file under root (as _held_row),
    each file read only when its stat (mtime_ns, size) differs from the last
    call's, kept in ~/.cache: the queue re-read every held file (json parse
    of each, a few thousand) at every re-plan."""
    import clues_only
    key = hashlib.sha256(str(root).encode()).hexdigest()[:12]
    cache_path = Path(cache_path or Path.home() / ".cache" / f"ct-held-rows-{key}.json")
    # What builder() judges by: a change to clues_only.py (or its tree) re-reads all.
    code = [os.stat(clues_only.__file__).st_mtime_ns, os.stat(clues_only.__file__).st_size]
    try:
        saved = json.loads(cache_path.read_text(encoding="utf-8"))
        saved = saved["files"] if saved["code"] == code else {}
    except (OSError, ValueError, KeyError, TypeError):
        saved = {}
    kept, rows = {}, []
    for path in clues_only.files(root):
        try:
            st = path.stat()
        except FileNotFoundError:
            continue  # filed or removed since the listing
        hit = saved.get(str(path))
        if hit and hit[0] == st.st_mtime_ns and hit[1] == st.st_size:
            row = hit[2]
        else:
            record = clues_only.read_path(path)
            if record is None:
                continue
            row = _held_row(record)
        kept[str(path)] = [st.st_mtime_ns, st.st_size, row]
        if row:
            rows.append(row)
    if kept != saved:
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"code": code, "files": kept}), encoding="utf-8")
            tmp.replace(cache_path)
        except OSError:
            pass
    return rows


def clues_only_rows(filed=(), cache_path=None, index=None):
    """An index-shaped row for each puzzle held as its clues alone that a
    builder can promote and a model may solve cold (clues_only.cold_solvable): unannotated, no answers, every
    clue readable, dated by its `year` or `date`. The index lists puzzles/
    alone, so without these the queue never sees them. An id in `filed` (the
    rows already read from puzzles/) is skipped: its puzzle file is the row,
    and a second row would queue it twice. Files are read through
    held_rows_cached(), so only those changed since the last call are parsed.
    With the clue `index` (fetch_puzzle.clue_index(), which the real queues
    pass), a puzzle whose clues are a held puzzle's is left out (clues_only.copy_of):
    its solve would be paid for and then refused at filing as a copy (book-11052
    and times-23059). It is judged here, not in the row cache: a puzzle filed
    since makes a copy of one that was not. The record stays in clues_only/.
    A row whose record is gone by then (filed or removed since the listing) is left out."""
    filed = set(filed)
    rows = [r for r in held_rows_cached(held_dir(), cache_path) if r["id"] not in filed]
    if index is None:
        return rows
    import clues_only
    held = ((r, clues_only.read(r["id"], held_dir())) for r in rows)
    return [r for r, record in held if record and not clues_only.copy_of(record, index)]


def clues_only_rows_of(ids):
    """clues_only_rows() of `ids`, none of which puzzles/ holds: each one's own record is read, and the clue index is
    opened only when one of them is a clues-only puzzle."""
    import clues_only
    out = []
    for pid in ids:
        record = clues_only.read(pid, held_dir())
        row = record and _held_row(record)
        if row:
            from fetch_puzzle import clue_index
            if not clues_only.copy_of(record, clue_index()):
                out.append(row)
    return out


PUZZLE_NAME = re.compile(r"-[0-9].*\.json\Z")


def corpus_mtimes(tree):
    """(stem, path, mtime) for every puzzle file one year folder under each
    series folder of tree: the files puzzle_paths.puzzle_files() globs
    (*/*/*-[0-9]*.json), in one os.scandir walk. The re-plan stats all ~56k
    of them every hour; through pathlib's glob and a Path per file that was
    ~50 of its ~100 CPU seconds, and at nice 19 on a loaded host the whole
    re-plan ran past POOL_PLAN_SECS and was killed every hour (10-15: 610s,
    659s, 1110s), so the queue was never re-read."""
    out = []

    def dirs(path):
        try:
            with os.scandir(path) as it:
                return [e.path for e in it if e.is_dir()]
        except OSError:
            return []

    for year in (y for s in dirs(tree) for y in dirs(s)):
        try:
            with os.scandir(year) as it:
                for e in it:
                    if PUZZLE_NAME.search(e.name):
                        try:
                            out.append((e.name[:-5], e.path, e.stat().st_mtime))
                        except OSError:
                            continue
        except OSError:
            continue
    return sorted(out, key=lambda t: t[1])


FULL_WALK_SECS = int(os.environ.get("CT_PLAN_FULL_WALK_SECS", 6 * 3600))


def _git(tree, *args):
    """Stdout of git run in tree, or None when it fails."""
    import subprocess
    try:
        out = subprocess.run(["git", "-C", str(tree), *args], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


def plan_state_path(index_path):
    import hashlib
    import tempfile
    key = hashlib.sha1(str(Path(index_path).resolve()).encode()).hexdigest()[:12]
    return Path(tempfile.gettempdir()) / f"ct-plan-rows-{key}.json"


def changed_since(tree, old_head, gone=None):
    """Puzzle files git says changed between old_head and HEAD, as paths; None
    when git cannot say. The burn commits every puzzle it touches, and a sync
    brings the others' in as commits, so this is the incremental feed for
    fresh_rows: no walk of the corpus. A list passed as gone is filled with the
    ids of puzzle files deleted or renamed away (db3444b2d4 times-18148 ->
    times-18149) that no file in the tree carries any more."""
    def names(*flags):
        out = _git(tree, "diff", "--name-only", "--no-renames", *flags, "-z", "--relative",
                   f"{old_head}..HEAD", "--", ".")
        if out is None:
            return None
        return [n for n in out.decode("utf-8", "replace").split("\0") if PUZZLE_NAME.search(n)]
    changed = names()
    if changed is None:
        return None
    kept = [Path(tree) / n for n in changed if (Path(tree) / n).exists()]
    if gone is not None:
        for n in names("--diff-filter=D") or []:
            if not (Path(tree) / n).exists():
                gone.append(Path(n).stem)
        alive = {f.stem for f in kept}
        gone[:] = [i for i in gone if i not in alive]
    return kept


class PlanState(NamedTuple):
    """The last whole pass's rows (plan_state), brought up to HEAD by git alone."""
    rows: dict         # {id: row} of the files it found newer than the index
    stale: list        # the files changed since it, to be read again
    gone: set          # ids whose file was deleted or renamed away
    new_gone: bool     # whether any of `gone` went since it
    walked_at: float   # when the corpus was last walked


def plan_state(path, built, tree):
    """The PlanState saved at `path` for the index written at `built`, None when none stands: another index, a walk
    over FULL_WALK_SECS old, or a commit git cannot compare with."""
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["built"] != built or time.time() - saved["walked_at"] >= FULL_WALK_SECS:
            return None
        dropped = []
        stale = changed_since(tree, saved["head"], dropped)
        if stale is None:
            return None
        return PlanState(saved["rows"], stale, set(saved.get("dropped", ())) | set(dropped), bool(dropped),
                         saved["walked_at"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


CHUNK = 2000  # puzzles per cached_map call, to bound its memory


def read_rows(files):
    """The index row of each puzzle file, off the row cache. In chunks: a stale index (every file newer than it) is
    the whole corpus, and one cached_map over it held every blob and row at once."""
    if not files:
        return []
    import fetch_puzzle
    import row_cache
    out = []
    for i in range(0, len(files), CHUNK):
        out += row_cache.cached_map("fetch_puzzle", fetch_puzzle.index_row, files[i:i + CHUNK],
                                    roots={"index_row_deps"}, deps=fetch_puzzle.index_row_deps)
    return out


def fresh_rows(rows, index_path=None, files=None, row_of=None, state_path=None):
    """The index's rows, each puzzle file written since the index was rebuilt
    read again (fetch_puzzle.index_row), and a file the index lacks added.

    The burn rebuilds the index once, as it starts, and a run lasts days. Its
    re-plan reads the backlog again so that what was filed or repaired since
    joins the queue, but off that index it saw neither: 10-14 sundaytough-2,
    filed five hours into a run, was not in it, and quiptic-71/166/230/321,
    repaired after the run's annotations failed on them, still read as the
    rows that failed. Every puzzle the run annotated read as un-annotated
    too, so the re-plan could not re-admit any id it had held. A stat of the
    corpus is under a second; only the files newer than the index are read.
    The corpus is the tree the index belongs to, as held_dir()'s is: INDEX
    read at call time, so a test that points it at a scratch index does not
    re-read the whole live corpus (CI 10-15 hung on it, cold row cache).
    files and row_of are for the self-test."""
    index_path = Path(INDEX if index_path is None else index_path)
    try:
        built = Path(index_path).stat().st_mtime
    except OSError:
        return rows
    known = {r["id"] for r in rows}
    saved_rows, state, walked_at = {}, None, time.time()
    # Ids whose puzzle file is gone (deleted or renamed): dropped from the rows,
    # and kept in the plan state so incremental re-plans keep them out until the
    # next full walk. A stale index row for one was queued, launched and failed
    # "no puzzle times-18148" as an alert.
    gone, new_gone = set(), False
    if files is None:
        # Incremental: the rows read at the last re-plan, and the commit they
        # were read at. Only what git says changed since is read again; the
        # corpus is walked (57k stats, 100s on a loaded host) at the first
        # re-plan and then every FULL_WALK_SECS, to catch what no commit shows.
        tree = index_path.parent
        state = Path(state_path) if state_path else plan_state_path(index_path)
        head = (_git(tree, "rev-parse", "HEAD") or b"").decode().strip()
        saved = plan_state(state, built, tree)
        if saved is not None:
            saved_rows, stale, gone, new_gone, walked_at = saved
        else:
            walk = corpus_mtimes(tree)
            stale = [Path(path) for stem, path, mtime in walk
                     if stem not in known or mtime > built]
            gone = known - {stem for stem, path, mtime in walk}
            new_gone = bool(gone)
    else:
        stale = []
        gone = known - {Path(f).stem for f in files}
        for f in files:
            try:
                if Path(f).stem not in known or Path(f).stat().st_mtime > built:
                    stale.append(f)
            except OSError:
                continue
    gone -= {Path(f).stem for f in stale}  # re-filed or moved under the same id: back
    if not stale and not saved_rows and not gone:
        return rows
    if not stale:
        fresh = []
    elif row_of is None:
        fresh = [r for r in read_rows(stale) if not series.unlisted(r["series"])]
    else:
        fresh = [row_of(f) for f in stale]
    by_id = {i: r for i, r in saved_rows.items() if i not in gone}
    by_id.update({r["id"]: r for r in fresh if not series.unlisted(r["series"])})
    if state is not None and (stale or not saved_rows or new_gone) and head:
        try:
            tmp = state.with_name(state.name + f".{os.getpid()}")
            tmp.write_text(json.dumps({"built": built, "head": head, "walked_at": walked_at,
                                       "rows": by_id, "dropped": sorted(gone)}), encoding="utf-8")
            os.replace(tmp, state)
        except OSError:
            pass
    out = [by_id.pop(r["id"], r) for r in rows if r["id"] not in gone]
    return out + list(by_id.values())


def fresh_rows_of(ids, index_path=None, row_of=None, state_path=None):
    """{id: row} for `ids`: what fresh_rows(index_rows()) has for them, for the cost of those ids. It reads the state
    the last whole pass left and writes none: what git says changed since is read again here if it is one of `ids`.
    With no state that stands, each id's own file is stat'd where the whole pass walks the corpus."""
    import puzzle_paths
    index_path = Path(INDEX if index_path is None else index_path)
    try:
        built = index_path.stat().st_mtime
    except OSError:
        return {}
    ids = dict.fromkeys(ids)
    rows, tree = index_rows_of(ids, index_path), index_path.parent
    saved = plan_state(Path(state_path) if state_path else plan_state_path(index_path), built, tree)
    if saved is not None:
        rows.update((i, saved.rows[i]) for i in ids if i in saved.rows)
        stale = [f for f in saved.stale if f.stem in ids]
        rows = {i: r for i, r in rows.items() if i not in saved.gone}   # one filed again is in `stale`
    else:
        stale = []
        for i in ids:
            listing = puzzle_paths.folder_listing(puzzle_paths.series_folder(i))
            if i not in listing:
                rows.pop(i, None)
            elif listing[i] and (i not in rows or listing[i].stat().st_mtime > built):
                stale.append(listing[i])
    rows.update((r["id"], r) for r in (map(row_of, stale) if row_of else read_rows(stale)) if not series.unlisted(r["series"]))
    return rows


def fresh_self_test():
    import tempfile
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        old, new, added = d / "quiptic-71.json", d / "quiptic-72.json", d / "sundaytough-2.json"
        for f in (old, new, added):
            f.write_text("{}")
        index = d / "index.json"
        index.write_text("{}")
        os.utime(old, (1000, 1000))
        os.utime(index, (2000, 2000))
        os.utime(new, (3000, 3000))
        os.utime(added, (3000, 3000))
        rows = [_row("quiptic-71", "2001-03-26"), _row("quiptic-72", "2001-04-02")]
        reread = []

        def row_of(f):
            reread.append(Path(f).stem)
            return _row(Path(f).stem, "2022-01-01", annotated=Path(f).stem == "quiptic-72")
        got = fresh_rows(rows, index, [old, new, added], row_of)
        want = [("quiptic-71", False), ("quiptic-72", True), ("sundaytough-2", False)]
        if [(r["id"], r["annotated"]) for r in got] != want or sorted(reread) != ["quiptic-72", "sundaytough-2"]:
            print(f"FAIL fresh_rows: {[(r['id'], r['annotated']) for r in got]}, re-read {reread} "
                  f"(want {want}, re-read the two newer than the index)", file=sys.stderr)
            bad += 1
        got = fresh_rows(rows, index, [old, added], row_of)
        if "quiptic-72" in [r["id"] for r in got]:
            print("FAIL fresh_rows kept a row whose puzzle file is gone", file=sys.stderr)
            bad += 1
        if fresh_rows(rows, d / "missing.json", [old, new, added], row_of) is not rows:
            print("FAIL fresh_rows without an index should return the rows as they are", file=sys.stderr)
            bad += 1
    return bad + incremental_self_test()


def incremental_self_test():
    """A re-plan after the first reads only what git says changed: no corpus
    walk and no re-read of the rest."""
    import subprocess
    import tempfile
    bad = 0
    walks, reread = [], []
    real_walk = globals()["corpus_mtimes"]

    def counting_walk(tree):
        walks.append(tree)
        return real_walk(tree)

    def row_of(f):
        reread.append(Path(f).stem)
        return _row(Path(f).stem, "2022-01-01", annotated=True)

    def git(d, *a):
        subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                       check=True, capture_output=True)

    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        tree = d / "puzzles"
        (tree / "quiptic" / "2001").mkdir(parents=True)
        for n in (71, 72, 73):
            (tree / "quiptic" / "2001" / f"quiptic-{n}.json").write_text("{}")
        index = tree / "index.json"
        index.write_text("{}")
        os.utime(index, (1000, 1000))
        git(d, "init", "-q")
        git(d, "add", "-A")
        git(d, "commit", "-q", "-m", "one")
        state = d / "state.json"
        rows = [_row("quiptic-71", "2001-03-26")]
        globals()["corpus_mtimes"] = counting_walk
        try:
            fresh_rows(rows, index, None, row_of, state)
            first = (len(walks), sorted(reread))
            walks.clear(), reread.clear()
            got = fresh_rows(rows, index, None, row_of, state)
            idle = (len(walks), sorted(reread), len(got))
            (tree / "quiptic" / "2001" / "quiptic-72.json").write_text('{"a": 1}')
            git(d, "commit", "-q", "-am", "annotate 72")
            walks.clear(), reread.clear()
            got = fresh_rows(rows, index, None, row_of, state)
            after = (len(walks), sorted(reread), [r["id"] for r in got if r["annotated"]])
            (tree / "quiptic" / "2001" / "quiptic-73.json").unlink()
            git(d, "commit", "-q", "-am", "rename 73 away")
            walks.clear(), reread.clear()
            got = fresh_rows(rows, index, None, row_of, state)
            ids = [r["id"] for r in got]
            git(d, "commit", "-q", "--allow-empty", "-m", "later")
            got2 = fresh_rows(rows, index, None, row_of, state)
            if "quiptic-73" in ids or "quiptic-73" in [r["id"] for r in got2] or walks:
                print(f"FAIL incremental fresh_rows kept a deleted file's row: {ids} "
                      f"{[r['id'] for r in got2]} walks {walks}", file=sys.stderr)
                bad += 1
        finally:
            globals()["corpus_mtimes"] = real_walk
    want = [(1, ["quiptic-71", "quiptic-72", "quiptic-73"]), (0, [], 3),
            (0, ["quiptic-72"], ["quiptic-71", "quiptic-72", "quiptic-73"])]
    if [first, idle, after] != want:
        print(f"FAIL incremental fresh_rows: {[first, idle, after]} (want {want}: one walk the "
              "first time, then only the committed change read, no walk)", file=sys.stderr)
        bad += 1
    return bad


def prune_redo_list():
    """Ghost rows (already fixed, or a convention series) neither block tails nor hide hints.
    Run by --backlog (once per burn launch) and by every --cover-first re-plan, so the 30-minute
    stamp is honoured during a long burn."""
    try:
        import prune_shape_queue
        if (n := prune_shape_queue.auto()) is not None:
            print(f"  shape redo list: pruned {n} settled rows", file=sys.stderr)
    except Exception as e:
        print(f"  shape redo list prune failed: {e}", file=sys.stderr)


CUT_SHORT_LOG = Path(os.environ.get("CT_CUT_SHORT_LOG") or Path.home() / ".cache" / "cut_short_clues.jsonl")


def single_instance_lock():
    """One --backlog at a time on this box: it peaks over a gigabyte, and two at
    once (the burn's and a hand run) swapped it on 11-14. A second one waits
    here for the first to finish, then plans from the state that left (the
    burn's caller bounds the wait with timeout, and reads an empty answer as
    an empty queue). Returns the open file; the lock lasts as long as it does."""
    import fcntl
    d = Path.home() / ".cache"
    d.mkdir(parents=True, exist_ok=True)
    fh = (d / "prereset_plan_backlog.lock").open("w")  # kept open: the lock
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("  --backlog already running; waiting for it", file=sys.stderr)
        fcntl.flock(fh, fcntl.LOCK_EX)
    return fh


GATE_MEMO_SECS = 3600  # a full gate pass at least this often: catches what no commit shows


def _gate_stamp():
    """What the gate's verdicts depend on besides the puzzle files: its code
    and data files, by size and mtime."""
    out = []
    for n in ("clue_cutoff.py", "fetch_puzzle.py", "validate_annotations.py", "provenance.py",
              "data/lexicon.tsv", "data/reread_unfixable.json"):
        try:
            st = (Path(__file__).resolve().parent / n).stat()
            out.append([n, st.st_size, st.st_mtime_ns])
        except OSError:
            out.append([n, None, None])
    return out


def memo_gate(clue_cutoff, ids):
    """clue_cutoff.gate(ids), skipping the ids that passed clean at the last
    pass whose files git says are unchanged since: each re-plan of a days-long
    burn reran the gate over ~31k puzzles (git ls-files, row-cache scan) for
    a handful of commits. State in ~/.cache, keyed on git HEAD and the gate's
    code/data stamp; a full pass every GATE_MEMO_SECS. Flagged ids are always
    gated again (the gate's own side effects, once per reading, stay its).
    What passed stays on record whether or not `ids` names it."""
    state = Path.home() / ".cache" / "ct-gate-clean.json"
    tree = Path(INDEX).parent
    head = (_git(tree, "rev-parse", "HEAD") or b"").decode().strip()
    stamp, now = _gate_stamp(), time.time()
    clean, began = set(), now
    try:
        saved = json.loads(state.read_text(encoding="utf-8"))
        if head and saved["stamp"] == stamp and now - saved["at"] < GATE_MEMO_SECS:
            out = _git(tree, "diff", "--name-only", "-z", "--relative", f"{saved['head']}..HEAD", "--", ".")
            if out is not None:  # None: git cannot say, so a full pass
                changed = {Path(n).stem for n in out.decode("utf-8", "replace").split("\0") if n}
                clean, began = set(saved["clean"]) - changed, saved["at"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    todo = [i for i in ids if i not in clean]
    print(f"  backlog: clue cut-short gate over {len(todo)} of {len(ids)} ids "
          f"({len(ids) - len(todo)} passed at the last pass)", file=sys.stderr, flush=True)
    flagged = clue_cutoff.gate(todo, log=CUT_SHORT_LOG) if todo else {}
    keep = [i for i in ids if i not in flagged]
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({"head": head, "stamp": stamp, "at": began,
                                     "clean": sorted((clean - set(flagged)).union(keep))}), encoding="utf-8")
    except OSError:
        pass
    return flagged


def _progress(what, since):
    """One line on stderr (the burn's log) saying a plan step is done and how
    long it took: the pre-wave plan runs for many minutes on a cold cache and
    printed nothing between its start and its queue, which read as a stall."""
    print(f"  backlog: {what} ({time.time() - since:.0f}s)", file=sys.stderr, flush=True)


def print_backlog(annotate_blocked, solve_blocked):
    """The queue's ids on stdout, from the index (fresh_rows: each file written
    since it was built read again); its head and how many of it
    are to be solved first on stderr, which is the burn's log. A puzzle whose
    scan is queued for an OCR re-read (scan_queue.open_requests) is left out
    like an annotate-blocked one: its clue may be misread, and the re-read
    decides. Not a cold solve that is let go (cold_let_go), a redo of other clues (redo_apart), nor an answered puzzle with only a clue or two in doubt
    (clue_doubts, doubt_holds). $CT_SERIES, a space-separated list of series keys, narrows it to
    those papers. Clues-only puzzles join it as clues_only_rows()."""
    import clue_cutoff
    import failed_inputs
    import scan_queue
    began = time.time()
    try:
        index = json.loads(INDEX.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"prereset_plan: {INDEX} is missing; run "
                         "python3 tools/fetch_puzzle.py --reindex-from-deploy")
    _progress(f"index read, {len(index['puzzles'])} rows", began)
    requests = scan_queue.open_requests()
    rows = fresh_rows(index["puzzles"])
    del index  # ~130 MB of objects, not needed again
    rows = rejudged(rows)
    _progress(f"{len(rows)} rows, those written since the index re-read", began)
    known = queued_already()
    apart = redo_apart(requests, rows, known=known)
    doubts = clue_doubts(requests, rows)
    rereads = {r["id"] for r in requests} - apart - doubts
    if requests:
        print(f"  {len(rereads)} OCR'd puzzles wait on a re-read of their scan, left out until it lands; {len(doubts)} "
              "answered ones with only a clue in doubt do not", file=sys.stderr)
    whole = {r["id"] for r in rows if r.get("hasSolutions") and not r["annotated"]}
    _progress("redos of a clue no re-read is about told apart", began)
    from fetch_puzzle import clue_index
    held_index = clue_index()
    held = clues_only_rows({r["id"] for r in rows}, index=held_index)
    # A listed puzzle whose solution reread is still due is put off, not solved and hinted on answers the checker
    # will not overrule; it joins the queue by itself once its edition is read. Hand requests stay.
    waiting = best_effort("solution reread wait", lambda: reread_waiting(rows, requested(rows)), set(), 0.4)
    if waiting:
        print(f"  {sum(1 for r in rows if r['id'] in waiting and not r['annotated'])} unhinted puzzles wait on "
              f"their solution reread ({len(waiting)} listed in all), left out until it lands; the newest page read the "
              f"ledgers here know of was read {newest_read(scan_queue.sources())}", file=sys.stderr)
    rereads |= waiting
    # Cold solves are held (cold_hold): only the hand requests and the puzzles solutions_wanted lets go lack answers here.
    best_effort("cold release", lambda: refresh_release(rows + held), None, 0.4)
    cold = cold_hold(rows + held, requested(rows + held), solve_blocked.split())
    if cold:
        print(f"  {len(cold)} puzzles lack answers and wait for their solution (cold solves are held), left out",
              file=sys.stderr)
    # A cold solve let go waits on no reread of its clues or solution (cold_let_go).
    free = cold_let_go(rows + held, cold, solve_blocked.split())
    if free & rereads:
        print(f"  {len(free & rereads)} puzzles let go to a cold solve have a reread asked and do not wait for it", file=sys.stderr)
    # Clues being corrected by hand from the page are wrong until their row is deleted: neither hinted nor solved.
    by_hand = scan_queue.by_hand(scan_queue.BY_HAND)
    if by_hand:
        print(f"  {len(by_hand)} puzzles wait for a hand correction of their clues, left out", file=sys.stderr)
    rereads = (rereads - free) | cold | by_hand
    copies, only = {}, os.environ.get("CT_SERIES", "").split()
    todo = backlog(rows + held, annotate_blocked.split() + sorted(rereads), solve_blocked.split(),
                   only, index=held_index, known=known, copies=copies)
    _progress(f"queue of {len(todo)} ordered, {len(held)} held clues-only", began)
    for p in todo[:5]:
        when = (f"{p['year']:<10}" if "year" in p
                else f"{p['date']:<10}" if "date" in p else "  undated  ")
        print(f"  {when}  {p['id']}", file=sys.stderr)
    if len(todo) > 5:
        print(f"  ... and {len(todo) - 5} older", file=sys.stderr)
    print(f"  {sum(1 for p in todo if not p.get('hasSolutions'))} of them lack answers "
          "and are solved cold first", file=sys.stderr)
    queued = {p["id"] for p in todo}
    # A cold clue_cutoff row cache (new code, a grown queue) is ~31k puzzle
    # reads: best_effort stores the rows made and goes on with only the
    # reread_unfixable holds, the next re-plan finishing the rest.
    ids = sorted(queued - known)  # one the queue holds already passed as it joined
    cut = best_effort("clue cut-short gate", lambda: memo_gate(clue_cutoff, ids),
                      clue_cutoff.held_only(ids), 0.5)
    # "*": no re-read can mend the puzzle, whichever clue is in doubt
    # an answered puzzle, or a cold solve let go, waits only on doubt_holds
    cut = {pid: why for pid, why in cut.items() if (doubt_holds(why) if pid in whole or pid in free else pid not in apart or "*" in why)}
    if cut:
        todo = [p for p in todo if p["id"] not in cut]
        queued -= set(cut)
        print(f"  {len(cut)} puzzles hold a clue cut short or garbled (tools/clue_cutoff.py), left out until "
              "their source is read again", file=sys.stderr)
    failed = set(annotate_blocked.split()) - set(full := failed_inputs.full_held())
    print_left_out(left_out(rows + held, queued | known, [
        ("not one of $CT_SERIES", {r["id"] for r in rows + held if only and r["series"] not in only}),
        ("held from hints too by tools/data/cold_hold.tsv (`all`)", set(full)),
        ("clues being corrected by hand (scan_queue.BY_HAND)", set(by_hand)),
        ("lacks answers, its solution is being looked for (tools/data/cold_hold.tsv)", cold),
        ("its hinting failed on these inputs (tools/failed_inputs.py)", failed),
        ("waits on its solution reread", waiting),
        ("waits on a re-read of its scan", rereads),
        ("its solve failed on these inputs (tools/failed_inputs.py)", set(solve_blocked.split())),
        ("its clues are another held puzzle's: a book and a newspaper share answers nightly (tools/carry_reprint_answers.py), "
         "two newspapers need a clue_index.REPRINTS row", copies),
        ("a clue cut short or garbled (tools/clue_cutoff.py)",
         {pid: why.get("*") or "in doubt: " + ", ".join(sorted(why)) for pid, why in cut.items()})]))
    print(f"  {sum(1 for r in held if r['id'] in queued)} of those are held clues-only; "
          "their solve derives the grid", file=sys.stderr)
    _progress("clue cut-short gate done, queue final", began)
    print(" ".join(p["id"] for p in todo))
    return 0


def blank_lights_asked_again(puzzle):
    """fetch_puzzle.blank_lights_asked_again: whether a solve may be asked for the blank lights."""
    import fetch_puzzle
    return fetch_puzzle.blank_lights_asked_again(puzzle)


def withheld_blank_self_test():
    """A model's partial solve whose only blank light is withheld is not solved again."""
    bad = 0
    clue = {"text": "To purchase chickory new prices", "enumeration": "6"}
    for withheld, want in ((True, False), (False, True)):
        held = {"why": "mid-clue", "clue": clue["text"]} if withheld else None
        puzzle = {"solutions": {"origin": "model", "model": "opus", "partial": ["22-down"]},
                  "entries": [{"number": 1, "direction": "across", "solution": "ABC",
                               "clue": {"text": "x", "enumeration": "3"}},
                              {"number": 22, "direction": "down", "clue": clue,
                               **({"annotationWithheld": held} if held else {})}]}
        if blank_lights_asked_again(puzzle) is not want:
            print(f"FAIL blank_lights_asked_again(withheld={withheld}) is not {want}", file=sys.stderr)
            bad += 1
    return bad


def unsolved(pid):
    """Whether the puzzle's file lacks an answer to any entry: the burn solves
    it cold before annotating it. A puzzle held clues-only has no answer yet."""
    import clues_only
    from fetch_puzzle import read_puzzle_file, withheld_stands
    from puzzle_paths import find, resolve_puzzle
    # A filed puzzle wins over a clues-only copy of the same id (a stale reading).
    if not find(pid) and clues_only.find(pid, held_dir()):
        return True
    return solve_owed(read_puzzle_file(resolve_puzzle(pid)))


def solve_owed(puzzle):
    """unsolved() of a puzzle in hand: False too for one with blank lights that is hinted
    round them, so a bag may take it (clue_bag.due_clues)."""
    if blank_lights_asked_again(puzzle):
        # A model's partial solve whose retry the solve ledger holds out (tools/failed_inputs.py)
        # is hinted round its blank lights, not solved again: one retry for the same inputs.
        if provenance.model_partial(puzzle):
            import failed_inputs
            return not failed_inputs.failed(failed_inputs.load(), "solve", [puzzle["id"]])
        return True
    return False


def newest_first(queue, rows):
    """The queue's ids round-robin newest first (round_robin), whatever order
    they came in; ids the index lacks keep their order at the back."""
    import shape_queue
    by_id = {r["id"]: r for r in rows}
    relist = shape_queue.puzzle_ids()
    # The re-annotation tier stays behind everything un-hinted, whatever the
    # dates: it is sorted apart and appended, never mixed into the round-robin.
    # A puzzle with a hint missing is un-hinted first, wherever it is listed.
    last = [i for i in queue if i in relist and i in by_id and by_id[i]["annotated"]]
    held = set(last)
    return ([r["id"] for r in round_robin([by_id[i] for i in queue if i in by_id and i not in held])]
            + [r["id"] for r in round_robin([by_id[i] for i in last])]
            + [i for i in queue if i not in by_id])


# A series is small, and hinting finishes it before the big dailies, when the
# coverage ledger knows of fewer than "known" of its puzzles, or failing that
# when fewer than "filed" of them are on file (owner 10-12: "Finishing some of
# the smaller puzzles fully might be more useful than getting all the times").
SMALL_SERIES = {"known": 500, "filed": 1500}
# A series this much hinted (hinted / filed) is nearly done, and goes ahead of
# the small ones whatever its size (owner 10-13: "Like the quiptic says 90%
# hinted maybe that's a better set to complete", nation at 65% having taken
# all day).
NEARLY_DONE = 0.85


def small_series(days=None):
    """The nearly-done and small series with puzzles left to hint, in the
    order hinting finishes them: those at least NEARLY_DONE hinted first, then
    those under SMALL_SERIES["known"], then those under SMALL_SERIES["filed"],
    each tier by fewest unhinted (filed - hinted) first.
    Counted off the newest day of tools/data/progress.json (days, else read).
    LAST's lanes stay last: their reasons hold whatever a series' size."""
    import progress
    days = progress.load() if days is None else days
    row = days[max(days)] if days else {}
    ranked = []
    for name, counts in row.items():
        known, filed, left = counts[progress.KNOWN], counts[progress.FILED], \
            counts[progress.FILED] - counts[progress.HINTED]
        tier = (0 if filed and counts[progress.HINTED] >= NEARLY_DONE * filed
                else 1 if known is not None and known < SMALL_SERIES["known"]
                else 2 if filed < SMALL_SERIES["filed"] else None)
        if tier is not None and left > 0 and name not in LAST:
            ranked.append((tier, left, name))
    return [name for *_, name in sorted(ranked)]


# A series with fewer unhinted puzzles than this (and at least one) is finished
# off ahead of everything but the lockout cut-offs and hand requests (owner
# 10-22: "Can we finish off series who has less than 200 unhinted puzzles
# first?").
FINISH_OFF = 200


def finish_off_series(days=None):
    """The series with 0 < unhinted (filed - hinted) < FINISH_OFF on the newest
    day of tools/data/progress.json (days, else read), fewest left first, name
    breaking ties. LAST's lanes stay out, as in small_series."""
    import progress
    days = progress.load() if days is None else days
    row = days[max(days)] if days else {}
    ranked = sorted((counts[progress.FILED] - counts[progress.HINTED], name)
                    for name, counts in row.items() if name not in LAST)
    return [name for left, name in ranked if 0 < left < FINISH_OFF]


# The series whose newest puzzles go first in the daily queue, right after the
# lockout cut-offs and hand requests: series -> how many of its newest answered
# puzzles. Search traffic lands on a paper's latest puzzles, and the Metro's
# bring far more clicks per page than the rest. The one place both the burn
# (head_of_queue) and the nightly's picker (daily_update.sh) read.
PRIORITY_SERIES = {"metro": 30}


def priority_ids(rows, series_window=None):
    """The ids of the newest answered puzzles of each PRIORITY_SERIES (series_window,
    else PRIORITY_SERIES) among the index rows, annotated ones included so the
    window is a fixed set that annotating does not slide; the series in
    listed order, newest first inside each. A puzzle that is not a cryptic
    (`style`) is left out."""
    window = PRIORITY_SERIES if series_window is None else series_window
    out = []
    for name, count in window.items():
        mine = [r for r in rows if r.get("series") == name and r.get("hasSolutions")
                and not r.get("style") and series.puzzle_day(r) is not None]
        mine.sort(key=lambda r: (series.puzzle_day(r), r["id"]), reverse=True)
        out += [r["id"] for r in mine[:count]]
    return out


def priority_first(queue, pinned, rows, tried=()):
    """pinned, then the queue's puzzles in priority_ids(rows), newest first,
    leaving out those a failure is on record for (tried)."""
    inq, taken = set(queue), set(pinned)
    return pinned + [pid for pid in priority_ids(rows)
                     if pid in inq and pid not in taken and pid not in tried]


def tried_before():
    """Ids the annotate or solve ledger (tools/failed_inputs.py, the one backlog()
    is given) holds out on the puzzle as it is now."""
    import failed_inputs
    data = failed_inputs.load()
    return set(failed_inputs.skipped(data, "annotate")) | set(failed_inputs.skipped(data, "solve"))


def small_first(queue, pinned, rows, small):
    """pinned, then the queue's puzzles in the series of small (small_series),
    series by series in that order, queue order inside each."""
    series_of = {r["id"]: r["series"] for r in rows}
    taken = set(pinned)
    return pinned + [pid for name in small for pid in queue
                     if series_of.get(pid) == name and pid not in taken]


REQUESTS = Path(os.environ.get("BURN_REQUESTS") or REPO / "tools" / "data" / "burn_requests.json")


def requested(rows, path=None):
    """The hand-request list (tools/data/burn_requests.json, puzzle ids the owner wants
    hinted first, e.g. rebus puzzles) minus the puzzles now fully annotated: an id
    drops out once the index shows its puzzle annotated with no clue missing."""
    try:
        ids = json.loads(Path(path or REQUESTS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    by_id = {r["id"]: r for r in rows}
    return [i for i in dict.fromkeys(ids)
            if not (by_id.get(i, {}).get("annotated") and not by_id[i].get("unannotated"))]


def cold_start_row(row, solve_blocked=()):
    """Whether the burn's run for this index row would begin with a cold solve: the puzzle lacks answers.
    A model's partial solve whose retry the solve ledger holds out is hinted round its blank lights, not
    solved again (unsolved()), so it is no cold start."""
    if row.get("hasSolutions"):
        return False
    return not (row.get("modelPartial") and row["id"] in set(solve_blocked))


def kept_fill(pid):
    """Whether a withdrawn run's fill waits for `pid` (tools/kept_fill.py, as tools/puzzle_worker.sh asks it):
    its next run starts from that fill, so it is no cold solve and the hold does not keep it."""
    import kept_fill as fills
    return fills.kept(pid)


def cold_hold(rows, asked=(), solve_blocked=()):
    """The ids of `rows` the burn does not start a cold solve for. Owner 12-10: "hold cold solving and help
    prioritize getting the solutions we need and only cold solve when a solution isn't there". Every puzzle
    without all its answers (a clues-only one, a partly keyed one, a model's partial solve) waits, except the hand
    requests (`asked`), a puzzle already solved by a run that withdrew (kept_fill) and the puzzles
    solutions_wanted.released lets go (every one its hold list, tools/data/cold_hold.tsv, does not hold today);
    runs already in flight finish. One gate for the start-of-run queue (print_backlog), the in-run re-plan
    (waiting_ids), the launch (--cold-held) and the nightly picker (daily_update.sh)."""
    import solutions_wanted
    asked = set(asked)
    # kept_fill last: it looks on the disk, and only the few thousand rows that lack answers need it.
    held = [r for r in rows if r["id"] not in asked and cold_start_row(r, solve_blocked) and not kept_fill(r["id"])]
    let_go = solutions_wanted.released(held)
    return {r["id"] for r in held if r["id"] not in let_go}


def cold_let_go(rows, cold, solve_blocked=()):
    """The ids of `rows` that lack answers and that cold_hold (its result, `cold`) lets go. They wait on no reread either:
    owner 12-15, "If you've looked hard and haven't found a solution we can cold solve", and "Are you actively looking for
    solution? If you aren't how is waiting helpful". The clue rereads run ~120 a day against 16,000 asked, so 1,343 puzzles
    waited on one for months; a later reread still corrects the clue, and its hint is then due again."""
    return {r["id"] for r in rows if r["id"] not in cold and cold_start_row(r, solve_blocked)}


def held_rows():
    """The index rows (and promotable clues-only ones) that lack answers and are no hand request: what the
    hold keeps waiting before any release (solutions_wanted)."""
    import failed_inputs
    from fetch_puzzle import clue_index
    rows = fresh_rows(index_rows(INDEX))
    rows = rows + clues_only_rows({r["id"] for r in rows}, index=clue_index())
    solve = failed_inputs.skipped_all(failed_inputs.load(), holds=False)["solve"]
    asked = set(requested(rows))
    return [r for r in rows if r["id"] not in asked and cold_start_row(r, solve)]


RELEASE_EVERY = 6 * 3600


def refresh_release(rows, now=None):
    """Re-evaluate the held rows' release (solutions_wanted.refresh) when the last evaluation is older than
    RELEASE_EVERY or was made under other rules (solutions_wanted.rules_sig: a changed solutions_wanted.py or
    tools/data/cold_hold.tsv, or a new day, so a hold's end date is crossed at the next start, not up to 6 hours on);
    the burn's run start and the nightly call it. A failure leaves the last state standing. `rows` may be a function
    giving them, called only when there is an evaluation to make."""
    import solutions_wanted
    now = time.time() if now is None else now
    last = solutions_wanted._load()
    if now - (last.get("at") or 0) < RELEASE_EVERY and last.get("sig") == solutions_wanted.rules_sig():
        return
    try:
        rows = rows() if callable(rows) else rows
        asked = set(requested(rows))
        held = [r for r in rows if cold_start_row(r) and r["id"] not in asked]
        if not held:  # nothing to judge: never write an empty state over the last one
            return
        solutions_wanted.refresh(held)
    except Exception as err:  # the last evaluation stands
        print(f"cold release refresh failed ({err}); the last evaluation stands", file=sys.stderr)


def cold_held_id(pid):
    """Whether the burn must not start a cold solve of `pid` now (pool_launch's last look): it lacks answers
    (unsolved(), the burn's own test) and is no hand request. A check that fails holds: a broken gate must
    not begin a solve."""
    try:
        return pid not in set(requested([])) and not kept_fill(pid) and unsolved(pid)
    except Exception as err:
        print(f"{pid}: cold-hold check failed ({err}); held", file=sys.stderr)
        return True


def cold_rows(given):
    """The rows the hold judges `given` by: the index's and those of files written since (fresh_rows_of), and a
    promotable clues-only record's (clues_only_rows). For those ids alone: a pass over all 110,000 for a few hundred
    queued ones took minutes and 550 MB, in the cloud's pick, the re-plan and the launch gate at once (12-24)."""
    rows = fresh_rows_of(given)
    held = clues_only_rows_of([i for i in dict.fromkeys(given) if i not in rows])
    return list(rows.values()) + held


def solve_held_out(rows):
    """The ids of `rows` whose solve the ledger holds out, for cold_start_row, which asks it of a model's partial
    solve alone: the others' records are not judged."""
    import failed_inputs
    partial = [r["id"] for r in rows if r.get("modelPartial")]
    return failed_inputs.failed(failed_inputs.load(), "solve", partial) if partial else []


def cold_held_many(given, rows=None, asked=None, unknown=None, solve=None):
    """The ids of `given` the burn starts no cold solve of now, in one pass (the launch's window, where
    --cold-held asked one id per python start). The same gate as the re-plan's (cold_hold, release included),
    less the hand requests. An id no row names is judged on its own file (cold_held_id, which fails closed)."""
    given = list(dict.fromkeys(given))
    rows = cold_rows(given) if rows is None else rows
    asked = set(requested([]) if asked is None else asked)
    unknown = cold_held_id if unknown is None else unknown
    known = {r["id"] for r in rows}
    wanted = set(given)
    held = cold_hold([r for r in rows if r["id"] in wanted], (), solve_held_out(rows) if solve is None else solve) - asked
    return [i for i in given if i in held or (i not in known and i not in asked and unknown(i))]


def newest_read(sources):
    """When the last page the ledgers of `sources` name was read ("never" for none): a reread made since is not known
    here, and its puzzle goes on waiting."""
    return max((row.get("readAt") or "" for _, _, row in sources.values()), default="") or "never"


def held_puzzle(pid):
    """Puzzle `pid`'s file, or None when there is none to read."""
    import puzzle_paths
    try:
        return json.loads(puzzle_paths.find_listed(pid).read_text(encoding="utf-8"))
    except (AttributeError, OSError, ValueError):
        return None


def reread_can_change(puzzle):
    """Whether a solution reread may change an answer of `puzzle`: it holds one the paper's printed solution gave. A
    model's own solve, a write-up's answer and one a person read off the print (solutions.hand) stand whatever the
    reread says, so a puzzle of only those waits for nothing."""
    import provenance
    return bool(set(provenance.printed_answers(puzzle)) - set(provenance.hand_lights(puzzle))
                - set(provenance.writeup_answers(puzzle)))


def reread_waiting(rows, asked=(), sources=None, read=held_puzzle):
    """The ids of `rows` put off while their solution reread is still due: listed by a registered fix reason (tools/reasons,
    tools/data/wrong_answers_unsure.json, solution_far_lag.json) and their source edition's ledger row not read since its
    REREAD stamp (fix_reasons.waiting, off scan_queue.sources(): the cached slim rows, never the filed.jsonl). The
    hinting a model would do on answers the checker will not overrule is wasted. Not deleted, not parked: the id is back
    in the next plan once the edition has been read after the fix. The hand requests (`asked`) are never put off, nor is
    a puzzle no answer of which the reread may change (reread_can_change, off its file: `read`)."""
    import fix_reasons
    import scan_queue
    held = scan_queue.sources() if sources is None else sources
    asked = set(asked)
    out = set()
    for r in rows:
        pid = r["id"]
        if pid in held and pid not in asked and fix_reasons.waiting(pid, held[pid][2]):
            puzzle = read(pid)
            if puzzle is None or reread_can_change(puzzle):
                out.add(pid)
    return out


def requested_first(queue, pinned, want):
    """pinned, then the queue's puzzles named in want (the request list), in the
    list's order."""
    taken, inq = set(pinned), set(queue)
    return pinned + [i for i in want if i in inq and i not in taken]


RECENT_DAYS = 365
# Pinned only by the self-test, so its older fixtures (dated 2026 against a real
# clock) are not all "recent"; None means the real date.
TODAY = None


def recent_first(queue, pinned, rows, today=None):
    """pinned, then the queue's never-annotated puzzles dated within RECENT_DAYS
    of today (owner 10-20: "puzzles newer than a year should go first"), newest
    first (queue is already newest first). A hinted puzzle is redo work, which
    redo_first pins ahead of this tier. Returns (order, count added)."""
    today = today or TODAY or dt.date.today()
    by_id = {r["id"]: r for r in rows}
    taken = set(pinned)
    new = []
    for pid in queue:
        row = by_id.get(pid)
        if pid in taken or row is None or row.get("annotated"):
            continue
        day = series.puzzle_day(row)
        if day is None or not 0 <= (today - day).days <= RECENT_DAYS:
            continue
        new.append(pid)
    return pinned + new, len(new)


def partly_hinted(rows):
    """{id: clues it lacks} for the puzzles that have hints and lack some (the
    index's `unannotated`). A run annotates only those clues, so each costs a
    fraction of a puzzle. Dropped 10-04 (fddc75119c), back at the front 10-15."""
    return {r["id"]: r["unannotated"] for r in rows if r.get("unannotated")}


def partly_first(queue, pinned, rows):
    """pinned, then the queue's partly hinted puzzles, fewest clues missing
    first, queue order among equals."""
    missing = partly_hinted(rows)
    taken = set(pinned)
    return pinned + sorted((pid for pid in queue if pid in missing and pid not in taken),
                           key=lambda pid: missing[pid])


def tails_first(queue, pinned, rows):
    """pinned, then the queue's bag-eligible tails (clue_bag.row_is_tail, the
    flagged-clue redo count included) in queue order, ahead of the partly
    hinted and the nearly-done/small-series stages. A bag forms only when its leader is a tail, so tails at the
    head are bagged and run together instead of each paying a session's fixed
    cost; resumes, lockout cut-offs, hand requests and the redo puzzles
    (redo_first) stay ahead in `pinned`."""
    import clue_bag
    by_id = {r["id"]: r for r in rows}
    taken = set(pinned)
    return pinned + [pid for pid in queue
                     if pid not in taken and clue_bag.row_is_tail(by_id.get(pid))]


def redo_first(queue, pinned, rows):
    """pinned, then the queue's redo puzzles in queue order: hinted (the index's
    `annotated`) with a live row on the shape re-annotation list
    (shape_queue.puzzle_ids), tails or not. Owner 12-04 ("How long until they
    are all redone? Can you prioritize them?"): lockout cut-offs and hand
    requests, then these, then everything else. Not a puzzle that is not a
    cryptic (`style`): the caller leaves those out of queue."""
    import shape_queue
    relist = shape_queue.puzzle_ids()
    by_id = {r["id"]: r for r in rows}
    taken = set(pinned)
    return pinned + [pid for pid in queue
                     if pid not in taken and pid in relist and by_id.get(pid, {}).get("annotated")]


def cold_row(row, kept=False):
    """True when `row` is an index row lacking solutions (a cold solve or a
    clues-only puzzle) and not `kept` at the front by a lockout or request.
    A partial blog key (`partial`, provenance.partial_lights) is not cold: all
    but a light or two are answered, and the solve fills only those."""
    return (bool(row) and not kept and not row.get("hasSolutions")
            and (not row.get("partial") or bool(row.get("modelPartial"))))


def head_of_queue(queue, pinned, rows, wanted=(), tagged=(), small=(), asked=(), finish=(), tried=(), pending=(), mostly=()):
    """(the queue newest first, the ids that go ahead of it in order): pinned
    (cut off by a lockout), then the hand requests (asked, requested()), then
    the redo puzzles (redo_first; owner 12-04), then
    the newest answered puzzles of the PRIORITY_SERIES (priority_first), then
    the series to finish off (finish, finish_off_series(); owner 10-22: "Can we
    finish off series who has less than 200 unhinted puzzles first?"), then the
    recent tier (recent_first), then the bag-eligible tails (tails_first), then the partly hinted (partly_first), then the nearly-done and small series' puzzles
    (small_first), then
    /showcase/'s wanted, then each series' No 1,
    then each series' oldest few, then the notable-tagged; each set in queue
    order but the oldest, which go oldest first. The whole queue is re-sorted,
    so ids the caller appended (puzzles made eligible mid-run) take their
    date's place rather than the back. A puzzle that is not a cryptic
    (`style`) is pinned only by a lockout: round_robin keeps it last.
    The cold solves go behind every answered puzzle in this order: the recent ones (recent_first) as before, then those in
    `mostly` (solutions_wanted.mostly_ids: released with most of their answers already filed, so only the few blank lights
    are solved), then the rest in their order. A cold solve in `pending` (reread_pending(): another machine is about to
    file its printed answers) goes after the others, a `mostly` one excepted."""
    queue = newest_first(queue, rows)
    straight = {r["id"] for r in rows if r.get("style")}
    # The re-annotation tier is pinned by nothing but a lockout: promote(),
    # first_issues() and oldest_per_series() choose from `cryptic` only.
    import shape_queue
    relist = shape_queue.puzzle_ids()
    by_id = {r["id"]: r for r in rows}
    cryptic = [pid for pid in queue if pid not in straight
               and not (pid in relist and by_id.get(pid, {}).get("annotated"))]
    front = list(pinned)
    pinned = requested_first(queue, list(pinned), list(asked))
    asked_n = len(pinned) - len(set(pinned) - set(asked)) if asked else 0
    asked_end = len(pinned)
    # owner 12-04: the hinted puzzles with a live redo row go right behind the
    # cut-offs and requests, tails or not (a redo puzzle with many clues due
    # is no bag tail and used to wait behind every new puzzle).
    pinned = redo_first([pid for pid in queue if pid not in straight], pinned, rows)
    redo_end = len(pinned)
    pinned = priority_first(queue, pinned, rows, tried)
    priority_end = len(pinned)
    # owner 10-22: "don't add the ones that we tried before or see unlikely to
    # work": only an answered puzzle with no annotate or solve failure on record
    # is lifted; the rest stay where the ordering below puts them.
    liftable = [pid for pid in cryptic if pid not in tried
                and by_id.get(pid, {}).get("hasSolutions")]
    pinned = small_first(liftable, pinned, rows, finish)
    base = len(pinned)
    pinned, recent_new = recent_first(
        [pid for pid in queue if pid not in straight], pinned, rows)
    cut = len(pinned)
    pinned = tails_first([pid for pid in queue if pid not in straight], pinned, rows)
    tails = len(pinned) - cut
    pinned = partly_first(cryptic, pinned, rows)
    partly = len(pinned) - cut - tails
    pinned = small_first(cryptic, pinned, rows, small)
    marks = [len(pinned)]
    pinned = promote(cryptic, pinned, wanted)
    marks.append(len(pinned))
    pinned = first_issues(cryptic, pinned)
    pinned = oldest_per_series(cryptic, pinned, rows)
    marks.append(len(pinned))
    pinned = promote(cryptic, pinned, tagged)
    marks.append(len(pinned))
    # Answered puzzles first (owner 10-21: "Should we do the ones with
    # solutions first"): one stable partition of the pins. Cold solves and
    # clues-only ones (cold solves fail ~86%) leave the head for the back of
    # the whole queue; lockout cut-offs and hand requests stay at the front.
    keep = set(front) | set(asked)
    cold = {pid for pid in pinned if pid not in keep and pid in by_id
            and not by_id[pid].get("hasSolutions")
            and (not by_id[pid].get("partial") or by_id[pid].get("modelPartial"))}
    kept = lambda n: sum(1 for pid in pinned[:n] if pid not in cold)
    stages = [kept(m) for m in marks]
    tails_k = kept(cut + tails) - kept(cut)
    partly_k = kept(cut + tails + partly) - kept(cut + tails)
    new_k = sum(1 for pid in pinned[base:base + recent_new] if pid not in cold)
    redo_k = sum(1 for pid in pinned[asked_end:redo_end] if pid not in cold)
    finish_k = sum(1 for pid in pinned[priority_end:base] if pid not in cold)
    priority_k = sum(1 for pid in pinned[redo_end:priority_end] if pid not in cold)
    recent_ids = set(pinned[base:base + recent_new])
    deferred = [pid for pid in pinned if pid in cold]
    pinned = [pid for pid in pinned if pid not in cold]
    # The round-robin rest gets the same partition: every cold or clues-only
    # puzzle goes behind every answered one, the formerly pinned ones first
    # (in pin order), then the rest in round-robin order.
    cold_rest = [pid for pid in queue if cold_row(by_id.get(pid), pid in keep) and pid not in cold]
    gone = cold | set(cold_rest)
    tail = deferred + cold_rest
    pending, mostly = set(pending), set(mostly)
    recent_t = [p for p in tail if p in recent_ids]
    mostly_t = [p for p in tail if p in mostly and p not in recent_ids]
    rest_t = [p for p in tail if p not in recent_ids and p not in mostly]
    tail = ([p for p in recent_t if p not in pending] + mostly_t + [p for p in rest_t if p not in pending]
            + [p for p in recent_t + rest_t if p in pending])
    queue = [pid for pid in queue if pid not in gone] + tail
    stages += [partly_k, asked_n, tails_k, new_k, redo_k, finish_k, priority_k]
    return queue, pinned, stages


#: The seconds best_effort always gives. The puzzles filed or repaired in the last hour are a few hundred
#: rows, seconds to make; with the soft deadline just past, 223 of 104,885 missing cost a re-plan its whole
#: showcase (12-23). The kill is minutes after the deadline, and an order is in hand by then (_early).
LEAST_EFFORT = 40


def best_effort(what, fn, empty, share):
    """fn(), or `empty` when its row cache is too cold to fill within `share`
    of the time left to CT_DEADLINE (tools/budget.py), or LEAST_EFFORT seconds
    where that is more: the re-plan then goes without it, and the rows made are stored, so a later re-plan has them.
    The head of the queue (lockout pins, the partly hinted, the small series)
    is read off the index alone, so a cold cache never holds it back."""
    import budget
    whole, left = os.environ.get("CT_DEADLINE"), budget.left()
    if left is not None:
        os.environ["CT_DEADLINE"] = str(time.time() + max(left * share, LEAST_EFFORT))
    try:
        return fn()
    except budget.Stopped:
        print(f"{what}: its row cache is cold, so this re-plan goes without it; "
              "the rows made are kept for the next", file=sys.stderr)
        return empty
    except FileNotFoundError as err:
        # A push replaying its commits takes new puzzle files off the disk for a moment.
        print(f"{what}: {err.filename} went while it was read (a push was replaying commits), "
              "so this re-plan goes without it", file=sys.stderr)
        return empty
    finally:
        if whole is not None:
            os.environ["CT_DEADLINE"] = whole


def cover_first(pinned):
    """The ids on stdin, each once, in head_of_queue()'s order with the
    indicator cover behind its pins: exactly the ids given, which is what
    pool_replan checks before taking the order. /showcase/'s wanted and the
    cover are best_effort(): each gets a share of the time to CT_DEADLINE.
    Both read rows of the whole corpus, so the order is written to
    $CT_PLAN_EARLY (_early) before the first and again before the second: a
    planner stopped at the limit then leaves an order to take.
    The summary goes to stderr, which is the burn's log."""
    import indicator_cover
    from solutions_wanted import mostly_ids
    small, cut, finish = small_series(), len(pinned), finish_off_series()
    # fresh_rows, as --backlog's: off the run-start index a puzzle that gained
    # answers since reads as cold and is deferred
    rows = fresh_rows(index_rows())
    from fetch_puzzle import clue_index
    rows = rows + clues_only_rows({r["id"] for r in rows}, index=clue_index())
    given = list(dict.fromkeys(sys.stdin.read().split()))
    if not given:
        print("cover-first: no ids on stdin: no plan", file=sys.stderr)
        return 3
    tagged, asked, tried, mostly = tagged_puzzles(), requested(rows), tried_before(), mostly_ids()
    pending = best_effort("reread pending", reread_pending, set(), 0.4)

    def lead(wanted):
        return head_of_queue(given, pinned, rows, wanted, tagged, small, asked, finish, tried, pending, mostly)
    first = lead(())
    _early(all_given(given, indicator_cover.order(first[0], {}, {}, first[1])[0]))
    wanted = best_effort("showcase", showcase_wanted, set(), 0.4)
    queue, pinned, n = lead(wanted) if wanted else first
    print(f"requested: {n[5]} queued puzzles on tools/data/burn_requests.json go first"
          + (f" ({', '.join(pinned[cut:cut + n[5]])})" if n[5] else ""), file=sys.stderr)
    print(f"redo: {n[8]} queued hinted puzzles with a live shape-list row go next "
          "(redone before any new hint)", file=sys.stderr)
    print(f"priority: {n[10]} queued puzzles of {', '.join(PRIORITY_SERIES) or 'none'} "
          f"(their newest answered) go first", file=sys.stderr)
    print(f"finish off: {n[9]} queued puzzles of {', '.join(finish) or 'none'} (under {FINISH_OFF} "
          f"unhinted each) go first", file=sys.stderr)
    print(f"recent: {n[7]} queued never-annotated puzzles dated in the last year go first",
          file=sys.stderr)
    cut += n[5] + n[7] + n[8] + n[9] + n[10]
    print(f"tails: {n[6]} queued puzzles with a few clues due go first (bagged)",
          file=sys.stderr)
    print(f"partly hinted: {n[4]} queued puzzles with some clues hinted go first",
          file=sys.stderr)
    print(f"nearly-done and small series: {n[0] - cut - n[6] - n[4]} queued puzzles of {', '.join(small) or 'none'} go first",
          file=sys.stderr)
    print(f"showcase: {n[1] - n[0]} queued puzzles /showcase/ wants go first",
          file=sys.stderr)
    print(f"tagged: {n[3] - n[2]} queued puzzles with a notable tag go first",
          file=sys.stderr)
    # Cold solves stay behind every answered puzzle: the cover
    # reorders only the answered part, the cold tail is appended as is.
    by_id, held = {r["id"]: r for r in rows}, set(pinned)
    cold_tail = [p for p in queue if cold_row(by_id.get(p), p in held)]
    gone = set(cold_tail)
    queue = [p for p in queue if p not in gone]
    print(f"answered first: {len(cold_tail)} cold or clues-only puzzles go behind "
          f"the other {len(queue)}", file=sys.stderr)
    uncovered = indicator_cover.order(queue, {}, {}, pinned)[0]
    _early(all_given(given, uncovered + cold_tail))
    ordered, picks, weight = best_effort(
        "indicator cover", lambda: indicator_cover.plan(queue, pinned), (uncovered, [], {}), 1.0)
    reached = set().union(*(m for _, m in picks))
    head = ", ".join(f"{pid} ({len(m)})" for pid, m in picks[:4])
    print(f"indicator cover: {len(picks)} puzzles reach {len(reached)} of {len(weight)} "
          f"unlinked indicators" + (f"; next {head}" if picks else ""), file=sys.stderr)
    whole = all_given(given, ordered + cold_tail)
    if whole is None:
        return 4
    print("\n".join(whole), flush=True)
    return 0


def all_given(given, ordered):
    """`ordered` with exactly the ids given: one lost on the way (a truncated
    order) goes last rather than making pool_replan discard the whole plan, and
    an order short of half of them is no plan at all (None)."""
    seen = set(ordered)
    lost = [p for p in given if p not in seen]
    if lost:
        print(f"cover-first: {len(lost)} of {len(given)} ids lost in planning, put last",
              file=sys.stderr)
    return None if len(lost) * 2 > len(given) else ordered + lost


def _early(ordered):
    """Write `ordered` whole to $CT_PLAN_EARLY, when set: what pool_replan takes if this process is stopped."""
    path = os.environ.get("CT_PLAN_EARLY")
    if path and ordered:
        tmp = Path(path + ".tmp")
        tmp.write_text("\n".join(ordered) + "\n", encoding="utf-8")
        tmp.replace(path)


def waiting_ids(given, pinned=(), asked=None, sources=None, cold=(), free=(), full=(), read=held_puzzle):
    """The ids of `given` (in order, once each) the burn's re-plan takes off its queue: still waiting on a solution
    reread (reread_waiting), or `cold`: lacking answers while cold solves are held (cold_hold). A cold solve let go (`free`, cold_let_go) waits on no reread. The lockout
    cut-offs and resumed runs (`pinned`) and the hand requests (`asked`, else requested()) stay, but a hand request
    held from everything (`full`, failed_inputs.full_held) goes too, as backlog() leaves it out. The rereads
    return through --backlog once their edition has been read; a held cold solve when the hold lifts for it."""
    given = list(dict.fromkeys(given))
    asked = set(requested([]) if asked is None else asked) | set(pinned)
    gone = reread_waiting([{"id": i} for i in given], asked, sources, read) - set(free) | (set(cold) - asked) | (set(full) - set(pinned))
    return [i for i in given if i in gone]


REREAD_PENDING_MAX_AGE = 6 * 3600
REREAD_PENDING_WAIT = 5


def reread_pending(path=None, now=None):
    """The ids in reread_pending.txt on the media share (CT_REREAD_PENDING overrides the path): puzzles another
    machine is about to file printed answers for, so a cold solve of one is wasted. Empty when the file is
    missing, unreadable, over REREAD_PENDING_MAX_AGE old, or the share is down or does not answer within
    REREAD_PENDING_WAIT seconds (read in a thread: a hung CIFS mount cannot be interrupted). One read a pass."""
    import threading
    import downloads
    path = path or os.environ.get("CT_REREAD_PENDING")
    if not path:
        if downloads.share_unreachable():
            return set()
        path = str(downloads.ROOT / "reread_pending.txt")
    out = []

    def read():
        try:
            if (now or time.time()) - os.stat(path).st_mtime <= REREAD_PENDING_MAX_AGE:
                out.append(set(Path(path).read_text(encoding="utf-8").split()))
        except (OSError, ValueError):
            pass

    worker = threading.Thread(target=read, daemon=True)
    worker.start()
    worker.join(REREAD_PENDING_WAIT)
    return out[0] if out else set()


def media_held(pid):
    """Whether filing `pid`'s answers needs the media disk's blog posts while the disk is
    missing or its share does not answer: the burn takes other work and picks the puzzle up
    once the disk is back."""
    import corroborate
    import downloads
    return corroborate.needs_posts(pid) and (downloads.share_unreachable() or downloads.disk_missing())


#: The most files one second_look_ids call reads. Ids found to have nothing left to look at
#: are written to second_look.scanned_path(), so the next call goes on past them instead of
#: reading the same newest rows again: a sweep of every row takes a few dozen calls.
SECOND_LOOK_SCAN = 4000


def second_look_ids(limit, rows=None, scan=SECOND_LOOK_SCAN, skip=(), index_path=INDEX):
    """Up to `limit` ids for the second look's sweep of published puzzles
    (tools/second_look.py, puzzle_worker.sh worker_lane_job): a cold solve (the
    index's solutionsUnofficial), answered and annotated, whose file still has a
    cryptic or double-definition light not looked at, newest first. `skip` are ids
    the caller has in hand (in flight, failed). An id whose file has no such light
    is remembered (second_look.scanned_path()) and never read again; at most `scan`
    files are read a call. No index to read is an error, not an empty list."""
    return [pid for pid, _ in second_look_lights(limit, rows, scan, skip, index_path)]


def second_look_bags(count, size=None, rows=None, scan=SECOND_LOOK_SCAN, skip=(), index_path=INDEX):
    """Up to `count` bags of ids for the sweep, newest first, each filled until it
    holds `size` lights (second_look.BAG_LIGHTS) or the candidates run out: one
    `claude` call looks at a whole bag. The last bag may be short; a puzzle is
    never split, so a bag may run a few lights over."""
    import second_look
    size = size or second_look.BAG_LIGHTS
    bags, cur, held = [], [], 0
    for pid, n in second_look_lights(10 ** 9, rows, scan, skip, index_path, lights=count * size):
        cur.append(pid)
        held += n
        if held >= size:
            bags.append(cur)
            cur, held = [], 0
    if cur:
        bags.append(cur)
    return bags[:count]


def second_look_lights(limit, rows, scan, skip, index_path, lights=float("inf")):
    """[(id, definition lights left)], at most `limit` ids and until `lights` are
    held, for second_look_ids and second_look_bags."""
    import second_look
    from fetch_puzzle import read_puzzle_file, resolve_puzzle
    if rows is None:
        rows = index_rows(index_path)
        if not rows:
            raise SystemExit(f"prereset_plan: no puzzle index at {index_path} (missing, unreadable or empty): "
                             "the second look has no puzzles to pick from")
    try:
        done = set(second_look.scanned_path().read_text(encoding="utf-8").split())
    except OSError:
        done = set()
    import failed_inputs
    skip = set(skip) | done | failed_inputs.full_held()
    rows = sorted((r for r in rows if r.get("annotated") and r.get("hasSolutions")
                   and r.get("solutionsUnofficial") and not r.get("numeric") and r["id"] not in skip),
                  key=lambda r: r.get("date") or "", reverse=True)
    out, empty, held = [], [], 0
    for r in rows[:scan]:
        if len(out) >= limit or held >= lights:
            break
        try:
            n = len(second_look.definition_lights(read_puzzle_file(resolve_puzzle(r["id"]))))
            if n:
                out.append((r["id"], n))
                held += n
            else:
                empty.append(r["id"])
        except (OSError, ValueError, KeyError, SystemExit):
            continue
    if empty:
        try:
            with open(second_look.scanned_path(), "a", encoding="utf-8") as f:
                f.write("\n".join(empty) + "\n")
        except OSError:
            pass
    return out


def plan_command():
    """--backlog, --waiting or --cover-first: the exit status."""
    if "--waiting" in sys.argv:  # ids on stdin -> those waiting on a reread; argv after it: ids that stay (pins)
        pins = sys.argv[sys.argv.index("--waiting") + 1:]
        given = sys.stdin.read().split()
        rows = cold_rows(given)
        solve = solve_held_out(rows)
        cold = cold_hold(rows, (), solve)
        import failed_inputs
        for pid in waiting_ids(given, " ".join(pins).split(), cold=cold, free=cold_let_go(rows, cold, solve),
                               full=failed_inputs.full_held(given)):
            print(pid)
        return 0
    if "--cover-first" in sys.argv:
        at = sys.argv.index("--cover-first")
        return cover_first(" ".join(sys.argv[at + 1:]).split())
    at = sys.argv.index("--backlog")
    args = sys.argv[at + 1:] + ["", ""]
    return print_backlog(args[0], args[1])


def nightly_annotate(limit, blocked, keyed_recent, today=None):
    """(fresh, older, keyed): the nightly's annotation queue (tools/daily_update.sh), over puzzles/index.json
    under the current directory, leaving out `blocked` (failed on their current inputs). IDs, not numbers: an id is
    what every step names and what tools/puzzle_paths.py finds a file by, and two papers can share a number.

    fresh: dated in the last two days or in `keyed_recent` (tools/daily_units.py keyed --recent), newest first,
    never cut. older: at most `limit` of the rest: the priority series (priority_ids, the burn's order too), then
    the small series nearest to fully hinted (small_series, likewise), then a series' first puzzle, then a partly
    annotated one, which costs only its missing clues; a puzzle that is not a cryptic (`style`,
    tools/puzzle_style.py) goes last. This is not head_of_queue()'s order, and need not be. keyed: the
    keyed_recent puzzles in fresh only because their answers just landed."""
    import index_store
    listed = index_store.listed_rows("puzzles/index.json")
    cutoff = (today or dt.date.today()) - dt.timedelta(days=2)
    todo = sorted(((series.puzzle_day(p) or dt.date.min, p["id"]) for p in listed
                   if not p["annotated"] and p.get("hasSolutions")
                   and not p.get("awaitsPreamble") and p["id"] not in blocked), reverse=True)
    fresh = [i for d, i in todo if d >= cutoff or i in keyed_recent]
    small = small_series()
    prio = priority_ids(listed)
    series_of = {p["id"]: p.get("series") for p in listed}
    straight = {p["id"] for p in listed if p.get("style")}
    partial = {p["id"]: p["unannotated"] for p in listed if p.get("unannotated")}

    def rank(i):
        return small.index(series_of[i]) if series_of[i] in small else len(small)

    older = sorted((i for _, i in todo if i not in fresh),
                   key=lambda i: (i in straight, prio.index(i) if i in prio else len(prio), rank(i),
                                  not series.is_first_issue(i), i not in partial, partial.get(i, 0)))
    return fresh, older[:limit], [i for d, i in todo if d < cutoff and i in keyed_recent]


def nightly_solve(limit, tried, today=None):
    """At most `limit` answerless puzzles for the nightly to solve and annotate, over puzzles/index.json and
    clues_only/ under the current directory (the same tree), leaving out `tried` (failed on their current inputs).

    A puzzle with too little clue text is not queued, only named on stderr: a grid nobody can read is not a solve
    a model can fail, the fix is fetching the clues again, and queued it would be the newest answerless puzzle every
    night. The line is fetch_puzzle.cold_solvable, which the burn's queue shares. A puzzle keyed from a blog's
    write-up is neither queued nor named: its blank light is the blog parser's to mend. A partial key
    (solutions.partial, the lights the blog left out on purpose) is queued, and the solve fills only those lights.

    Order: the last two days first (a prize puzzle withholds its key for a week), then the small series
    (small_series), then a series' first puzzle, newest first. Puzzles held as their clues alone
    (tools/clues_only.py) are solved here too, those a builder can promote; dateless reprints, they go last within
    their series' place. A puzzle that is not a cryptic (`style`) goes last of all."""
    import clues_only
    import index_store
    from fetch_puzzle import clue_index, cold_solvable
    listed = index_store.listed_rows("puzzles/index.json")
    unsolved_ids = {p["id"] for p in listed if not p.get("hasSolutions")}
    readable = {}  # id -> (present, total), only for puzzles the index flags
    unsolvable = set()
    for p in listed:
        if p["id"] in unsolved_ids and not cold_solvable(p):
            unsolvable.add(p["id"])
            if not p.get("writeupKeyed"):
                readable[p["id"]] = (p["clues"]["present"], p["clues"]["total"])
    if readable:
        print("not queued for a cold solve, too little clue text to read: "
              + ", ".join(f"{i} ({readable[i][0]}/{readable[i][1]} clues)"
                          for i in sorted(readable)), file=sys.stderr)
    small = small_series()
    # Cold solves are held (cold_hold, the burn's own gate): only the hand requests and the puzzles
    # solutions_wanted.released lets go are offered.
    by_id = {p["id"]: p for p in listed}
    records = held_rows_cached(Path("clues_only"))

    def is_copy(pid):
        # Clues that are a held puzzle's: its solve would be refused at filing. The question reads the clue index of
        # the whole corpus off the disk, so it is asked of the few the order below reaches, not of every record held.
        return clues_only.copy_of(clues_only.read(pid, Path("clues_only")), clue_index()) is not None

    unsolved_rows = [by_id[i] for i in unsolved_ids]
    asked = set(requested([]))
    # re-evaluates the release when the last evaluation is RELEASE_EVERY old
    refresh_release(lambda: [r for r in unsolved_rows + [c for c in records if not is_copy(c["id"])]
                             if r["id"] not in asked])
    tried = set(tried) | cold_hold(unsolved_rows + records, asked)
    cutoff = (today or dt.date.today()) - dt.timedelta(days=2)
    straight = {p["id"] for p in listed if p.get("style")}

    def key(name, day, pid):
        return (pid not in straight, day >= cutoff, -(small.index(name) if name in small else len(small)),
                series.is_first_issue(pid), day, pid)

    todo = sorted([(key(p.get("series"), series.puzzle_day(p) or dt.date.min, p["id"]), False)
                   for p in listed
                   if p["id"] in unsolved_ids and p["id"] not in unsolvable
                   and not p.get("awaitsPreamble")
                   and p["id"] not in tried]
                  + [(key(r.get("series"), dt.date.min, r["id"]), True) for r in records
                     if r["id"] not in tried], reverse=True)
    chosen = []
    for (*_, pid), clues_alone in todo:
        if len(chosen) == limit:
            break
        if not (clues_alone and is_copy(pid)):
            chosen.append(pid)
    return chosen


def nightly_pick(argv):
    """`annotate MAX BLOCKED KEYED_RECENT` prints three lines (fresh, older, keyed); `solve MAX BLOCKED` prints
    one. The id lists are space- or newline-separated."""
    if argv[0] == "annotate":
        limit, blocked, keyed = argv[1:]
        for ids in nightly_annotate(int(limit), set(blocked.split()), set(keyed.split())):
            print(" ".join(ids))
    else:
        limit, tried = argv[1:]
        print(" ".join(nightly_solve(int(limit), set(tried.split()))))
    return 0


def main():
    if "--nightly-pick" in sys.argv:
        return nightly_pick(sys.argv[sys.argv.index("--nightly-pick") + 1:])
    if "--second-look" in sys.argv:
        at = sys.argv.index("--second-look")
        # --second-look N [ID ...]: the ids after N are skipped (in flight, failed)
        if "--bags" in sys.argv:
            # --bags: N bags of ids, one a line, each of about BAG_LIGHTS lights
            rest = [a for a in sys.argv[at + 2:] if a != "--bags"]
            for bag in second_look_bags(int(sys.argv[at + 1]), skip=rest):
                print(" ".join(bag))
            return 0
        print(" ".join(second_look_ids(int(sys.argv[at + 1]) if at + 1 < len(sys.argv) else 20,
                                       skip=sys.argv[at + 2:])))
        return 0
    if "--cover-first" in sys.argv or "--backlog" in sys.argv or "--waiting" in sys.argv:
        # one plan lists the corpus once: each row map asks the same listing
        import puzzle_paths
        import shape_queue
        puzzle_paths.hold_snapshot()
        _lock = single_instance_lock() if "--backlog" in sys.argv else None  # held until the process exits
        if "--waiting" not in sys.argv:
            prune_redo_list()
        # ... and holds the redo list as it then is: it is asked after each queued puzzle, and each
        # ask stats every shard (249: over two minutes of a re-plan's ten, 12-23). So with the folders.
        with shape_queue.steady(), puzzle_paths.listed_once():
            return plan_command()
    if "--cold-held-many" in sys.argv:  # ids on stdin -> those the burn starts no cold solve of now
        for pid in cold_held_many(sys.stdin.read().split()):
            print(pid)
        return 0
    if "--cold-held" in sys.argv:  # exit 0: the burn starts no cold solve of this id now
        return 0 if cold_held_id(sys.argv[sys.argv.index("--cold-held") + 1]) else 1
    if "--rush" in sys.argv:
        rest = sys.argv[sys.argv.index("--rush") + 1:]
        return set_rush(rest[0] if rest and not rest[0].startswith("-") else None)
    if "--resets" in sys.argv:
        return show_resets()
    if "--resets-left" in sys.argv:
        rest = sys.argv[sys.argv.index("--resets-left") + 1:]
        return set_resets_left(rest[0] if rest else None)
    if "--refresh-bridge-mean" in sys.argv:
        rest = sys.argv[sys.argv.index("--refresh-bridge-mean") + 1:]
        return refresh_bridge_mean(rest[0] if rest else Path(os.environ.get("CT_MAIN_CHECKOUT") or REPO))
    if "--natural-only" in sys.argv:
        rest = sys.argv[sys.argv.index("--natural-only") + 1:]
        return set_natural_only(rest[0] if rest and not rest[0].startswith("-") else None)
    if "--weekly" in sys.argv:  # the only mode now; kept for old callers
        return 0
    if "--self-test" in sys.argv:
        return self_test()
    if "--media-held" in sys.argv:
        return 0 if media_held(sys.argv[sys.argv.index("--media-held") + 1]) else 1
    if "--unsolved" in sys.argv:
        return 0 if unsolved(sys.argv[sys.argv.index("--unsolved") + 1]) else 1
    if "--why" in sys.argv:  # the cap behind the last width, for the burn's pause line
        try:
            home = Path(os.environ.get("CT_MAIN_CHECKOUT") or REPO)
            print(json.loads((home / mem_gate.BURN_STATE).read_text()).get("why") or "")
        except (OSError, ValueError):
            print("")
        return 0
    if "--deadline" in sys.argv:  # EPOCH as the burn's log prints it, on the machine's own clock
        print(time.strftime("%a %H:%M", time.localtime(int(sys.argv[sys.argv.index("--deadline") + 1]))))
        return 0
    if "--width" in sys.argv:
        at = sys.argv.index("--width")
        w, pace = widths(sys.argv[at + 1] if at + 1 < len(sys.argv) else None,
                         0 if "--may-pause" in sys.argv else 1)
        print(w if pace is None else f"{w} {pace}")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
