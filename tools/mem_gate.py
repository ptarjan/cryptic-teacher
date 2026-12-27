"""Is there memory, and CPU, for one more unit? The queues (tools/edition_queue.py,
tools/unit_queue.py) size their pools in CPU slots, so the pools alone can
outrun the host. A queue asks `room()` before starting a unit and, when it
says no, leaves the unit for its next plan. Running units are never touched.

`available()` already holds what running units use; `room()` charges only
the units begun this pass, which have not grown yet, and the one to start.
`unit_costs()` prices each kind at the largest resident size (process plus
children) of its running units, at least UNIT_MIN; a kind none of whose
units runs is charged UNIT.

`available()` is the kernel's own figure: MemAvailable in /proc/meminfo on
Linux; on macOS the free, speculative, purgeable and file-backed page counts
from sysctl, times the page size. None when neither can be read (then
`room()` allows the start: no figure, no gate).

`cpu_room()` is the same question for CPU: the one-minute load average,
plus the units begun this pass, under LOAD_PER_CORE per core. A unit that
waits on the desktop or the network sleeps and adds no load, so the gate
holds back only CPU-bound starts on a host already oversubscribed.
tools/unit_queue.py, whose units all run at nice 19, reads `foreground_load()`
instead: the run queue less nice-19 work, which yields to anything less nice
and so never oversubscribes the host for the bridge or a shell.

`idle_room()` asks it of a unit whose work runs on this host's CPU (a Trove
article's OCR and grid search, the Listener's Tesseract): whether
`idle_cores()`, the cores /proc/stat found idle over about the last
IDLE_SPAN_S (everything's busy time counted: the burn's, other agents', the
queue's own units'), less one core for each such unit begun this pass,
leaves IDLE_MIN. Such a pool is then as wide as the idle cores, never its
fixed count on a busy host, and the burn, whose quota expires at each reset,
keeps the CPU first. The load average is no measure of that: it counts
processes waiting on disk, and a busy box sits under LOAD_PER_CORE.

`burn_starved()` puts the pre-reset burn first: tools/prereset_plan.py
writes BURN_STATE (its need, memory cap, cpu cap and width) at every plan,
and while its cpu cap holds it below what its need and memory allow, no
unit starts, so the cores the queue would take go to the burn. A state
older than BURN_STALE_S, or none, means no burn is planning: no gate."""
import collections
import json
import os
import subprocess
import threading
import time
from pathlib import Path

import gitio
import json_merge

#: Memory (bytes) that must stay available after a start, and one unit's share
#: (CT_MEM_FLOOR overrides: tests run ticks on a host whose own memory must
#: not gate them). 12-19: 3 GB held the desktop at 10 units with 4.5-6 GB available, no swap and a
#: third of its CPU idle: a step up already keeps the 95% fall (about 2 GB) on top of this, and the
#: swap and fault step-downs catch the rest.
FLOOR = int(os.environ.get("CT_MEM_FLOOR") or 2 << 30)
UNIT = 600 << 20
UNIT_MIN = 128 << 20
#: Runnable processes per core past which no unit starts: 2 keeps a 4-core
#: host under load 8, so the bridge and an interactive shell still get a core
#: (CT_LOAD_PER_CORE overrides: tests run ticks on a host whose own load must
#: not gate them).
LOAD_PER_CORE = float(os.environ.get("CT_LOAD_PER_CORE") or 2)

_MAC = ("vm.page_free_count", "vm.page_speculative_count", "vm.page_purgeable_count",
        "vm.page_pageable_external_count")


def _sysctl(key):
    return int(subprocess.run(["sysctl", "-n", key], capture_output=True, text=True, check=True, timeout=5).stdout)


#: Memory pressure (PSI "full" avg10, percent of time every task stalled on
#: memory) past which no unit starts, and the most unit children (every kind
#: but fetches) at once. Env, read at each call: CT_PSI_MAX, CT_UNIT_CEILING;
#: CT_MEMINFO and CT_PSI_PATH move the files read (tests, other hosts).
PSI_MAX = 10.0
#: Ten: a read unit holds 45-100 MB here now that its OCR, grid search and
#: solution-grid reading run on the desktop (ocr_remote.CALLS); the PSI and
#: MemAvailable gates stay the safety.
UNIT_CEILING = 10


def psi_max():
    return float(os.environ.get("CT_PSI_MAX") or PSI_MAX)


#: A file holding one number overrides CT_UNIT_CEILING while the queue runs, so
#: a watcher can move the ceiling (say, by the Windows host's free RAM on the
#: desktop) without a restart; absent or unreadable, the env/default applies.
CEILING_FILE = "~/.cache/corpus_queue/unit_ceiling"


def unit_ceiling():
    try:
        with open(os.path.expanduser(os.environ.get("CT_UNIT_CEILING_FILE") or CEILING_FILE)) as f:
            return max(1, int(f.read().strip()))
    except (OSError, ValueError):
        pass
    return int(os.environ.get("CT_UNIT_CEILING") or UNIT_CEILING)


#: The ceiling controller (Windows host RAM/CPU -> the CEILING_FILE number; was the desktop's
#: ceiling_ctl.sh). Opt-in by env: CT_CEILING_HOST (ssh target; default the first of CT_YIELD_HOSTS;
#: "0" turns it off), CT_CEILING_METRICS (default: the VLM host's /metrics, passed by the caller),
#: CT_CEILING_LO/HI (8/32), CT_CEILING_CPU_HI/LO (90/80), CT_CEILING_EVERY (120 s); the page-cache
#: drop is CT_GAME_DROP_CACHE. The VLM slows ~2x when Windows CPU is pegged (10-21 A/B: 6 scans
#: paused -> CPU 97 -> 67%, asks 3.1 -> 5.8/min), so it steps down above CPU_HI, up only below CPU_LO.
#: It writes the same file unit_ceiling() reads, so a manual pin holds until the next step moves it.
CEILING_EVERY = 120
#: A return of the owner (away mode, below) ends the newest units for up to RETURN_ROUNDS rounds, each
#: waiting up to RETURN_WAIT seconds for them to exit before the cold-cache drop. While away, UNSURE_HOLD
#: probes in a row that cannot say (ssh down) count as back; one holds the state.
RETURN_ROUNDS = 2
RETURN_WAIT = 25
UNSURE_HOLD = 2
#: The most the controller steps the ceiling up to (11-14: 24 bound while Windows CPU sat at 34-75%,
#: free RAM 4-7 GB, the VLM at half its asks); the step-down on low free RAM / high CPU is unchanged.
CEILING_HI = 32
#: The VM's page cache refills 0.4-1 GB a minute (buffers/ledgers/page images), so dropping only under
#: 3000 MB free kept Windows at 1.7-2.5 GB and the ceiling at 16-18 (11-14); a drop under DROP_BELOW_MB
#: keeps it near 5 GB, where the ceiling steps up. CT_CEILING_DROP_BELOW / CT_CEILING_SETTLE override.
DROP_BELOW_MB = int(os.environ.get("CT_CEILING_DROP_BELOW") or 4800)
DROP_SETTLE = int(os.environ.get("CT_CEILING_SETTLE") or 40)


#: The VM's own swap traffic (pswpin+pswpout, MB a minute) over which the ceiling steps down, and
#: over which it never steps up (11-14 #household: 405 MB/min in and out of swap stalled the bridge
#: while Windows free RAM read roomy enough to step up). CT_SWAP_DOWN / CT_SWAP_HOLD override. 11-15: 30/5 let swap sit at 25 MB/min; Paul wants it at zero.
SWAP_DOWN_MB = int(os.environ.get("CT_SWAP_DOWN") or 10)
SWAP_HOLD_MB = int(os.environ.get("CT_SWAP_HOLD") or 2)
#: Windows hard page faults a second (Memory\Pages Input/sec) over which the ceiling steps down,
#: and over which it never steps up (11-14 23:30: 32 units, Windows 218-356 MB free and ~3,500
#: pages/s read back from disk between cache drops, while every post-drop reading looked roomy).
#: CT_FAULTS_DOWN / CT_FAULTS_HOLD override.
FAULTS_DOWN = int(os.environ.get("CT_FAULTS_DOWN") or 1500)
FAULTS_HOLD = int(os.environ.get("CT_FAULTS_HOLD") or 400)


def swap_pages(path="/proc/vmstat"):
    """pswpin + pswpout so far (pages), or None."""
    try:
        with open(path) as f:
            return sum(int(line.split()[1]) for line in f if line.startswith(("pswpin ", "pswpout ")))
    except (OSError, ValueError, IndexError):
        return None


#: Severe memory pressure halves the ceiling toward its floor instead of stepping -2 (11-16 09:52: 32
#: units at once after a paused hour, 6.6/8 GB swap at 2.5-7.4 GB/min, load 65, the OOM killer took the
#: plan child; -2 every 120 s was far too slow). Over SEVERE_SWAP_MB of VM swap a minute, Windows under
#: SEVERE_FREE_MB free, or hard faults over twice FAULTS_DOWN. CT_SEVERE_SWAP / CT_SEVERE_FREE override.
SEVERE_SWAP_MB = int(os.environ.get("CT_SEVERE_SWAP") or 200)
SEVERE_FREE_MB = int(os.environ.get("CT_SEVERE_FREE") or 1000)
#: A relaunched queue ramps up from here, never from the last stored ceiling (CT_CEILING_START).
CEILING_START = int(os.environ.get("CT_CEILING_START") or 12)
#: Running units under the ceiling by more than this: the ceiling is not what binds, so free RAM read on
#: a part-idle queue says nothing about the load the full ceiling would bring, and it does not step up.
IDLE_SLACK = 2


#: Windows free RAM lines for the ceiling (MB): under DOWN_FREE_MB it steps -2, over UP_FREE_MB it may step +2.
#: They keep room for a game to launch (no Windows pagefile: a game that finds the VM holding the RAM crashes).
DOWN_FREE_MB = 2000
UP_FREE_MB = 4500
#: Away mode: the owner is not at the desktop (no input for AWAY_IDLE_MIN minutes or more, no game, video
#: or 3D), so Windows needs only the reserve that keeps itself healthy, not room for a game. The step-down
#: line is the old severe line (1000 MB), the halving line half of it, the step-up line a modest 2000 MB (the
#: normal line is 4500) and the cold-cache drop runs under 2300 (the normal 4800 sits 300 over its step-up
#: line, the same gap). The moment he is back, return_plan() restores the normal lines at once.
#: CT_AWAY_IDLE_MIN / CT_AWAY_DOWN_FREE / CT_AWAY_SEVERE_FREE / CT_AWAY_UP_FREE / CT_AWAY_DROP_BELOW override;
#: CT_AWAY=0 turns away mode off; CT_AWAY_WATCH_EVERY is the seconds between idle probes while away.
AWAY_IDLE_MIN = int(os.environ.get("CT_AWAY_IDLE_MIN") or 10)
AWAY_DOWN_FREE_MB = int(os.environ.get("CT_AWAY_DOWN_FREE") or SEVERE_FREE_MB)
AWAY_SEVERE_FREE_MB = int(os.environ.get("CT_AWAY_SEVERE_FREE") or SEVERE_FREE_MB // 2)
AWAY_UP_FREE_MB = int(os.environ.get("CT_AWAY_UP_FREE") or 2000)
AWAY_DROP_BELOW_MB = int(os.environ.get("CT_AWAY_DROP_BELOW") or AWAY_UP_FREE_MB + 300)
AWAY_WATCH_EVERY = int(os.environ.get("CT_AWAY_WATCH_EVERY") or 25)
AWAY_ON = os.environ.get("CT_AWAY", "1") != "0"


def drop_below_mb(away=False):
    """The Windows free RAM (MB) under which the cold-cache drop runs."""
    return AWAY_DROP_BELOW_MB if away else DROP_BELOW_MB


#: Seconds over which the CPU time of idle-class processes is measured beside each Windows CPU reading.
IDLE_CLASS_SPAN = 5


def idle_class_ticks(proc="/proc"):
    """{(pid, start time): CPU ticks used so far} of the processes now in the idle scheduling class (SCHED_IDLE)."""
    out = {}
    try:
        pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return out
    for p in pids:
        try:
            with open(f"{proc}/{p}/stat") as f:
                text = f.read()
            stat = text[text.rindex(")") + 2:].split()  # (from field 3 on; the name before may hold spaces)
            if int(stat[38]) == 5:  # field 41, the policy: SCHED_IDLE
                out[(int(p), int(stat[19]))] = int(stat[11]) + int(stat[12])
        except (OSError, ValueError, IndexError):
            continue
    return out


def idle_class_percent(before, after, seconds, ncpu, hz):
    """The percent of `ncpu` processors the idle-class processes used between two idle_class_ticks readings `seconds`
    apart. Only a process in both counts (one that started, ended or changed class between them is left out, so the
    figure errs low, which only makes a step up harder)."""
    used = sum(max(0, ticks - before[key]) for key, ticks in after.items() if key in before)
    return 100 * used / hz / seconds / ncpu


def idle_class_share(span=IDLE_CLASS_SPAN):
    """idle_class_percent over the next `span` seconds. 0 without SCHED_IDLE (the Mac), and 0 when this process is in
    the idle class itself: its units would then not be run ahead of the others."""
    idle = getattr(os, "SCHED_IDLE", None)
    if idle is None or os.sched_getscheduler(0) == idle:
        return 0
    before, start = idle_class_ticks(), time.monotonic()
    time.sleep(span)
    after = idle_class_ticks()
    return idle_class_percent(before, after, time.monotonic() - start, os.cpu_count() or 1, os.sysconf("SC_CLK_TCK"))


def ceiling_step(ceiling, free_mb, cpu, lo=8, hi=24, cpu_hi=90, cpu_lo=80, swap_mb=None, faults=None,
                 low_mb=None, running=None, away=False, idle_cpu=0):
    """The new ceiling: halved (toward lo) under severe pressure (VM swap over SEVERE_SWAP_MB a minute,
    Windows free under SEVERE_FREE_MB, faults over 2 x FAULTS_DOWN); else -2 when Windows has under 2000 MB
    free (free_mb, or low_mb, the reading before a cache drop), CPU is over cpu_hi, the VM swaps over
    SWAP_DOWN_MB a minute or Windows hard-faults over FAULTS_DOWN pages a second; +2 when over 4500 MB
    free, CPU (unknown counts as busy) under cpu_lo, swap still (under SWAP_HOLD_MB a minute) and faults
    under FAULTS_HOLD (unknown counts as still), and the `running` units (None: unknown) are not more than
    IDLE_SLACK under the ceiling. Faults step it down only while the free figure (or low_mb) is not over the
    step-up line; over it they just hold a step up. Clamped to lo..hi. No RAM figure: unchanged.
    `away` (the owner is off the desktop): the Windows free lines are AWAY_SEVERE_FREE_MB (halve),
    AWAY_DOWN_FREE_MB (-2) and AWAY_UP_FREE_MB (+2) in place of SEVERE_FREE_MB, 2000 and 4500; every other
    rule is the same. away=False is the rule as it always was.
    `idle_cpu` is the part of `cpu` (percent) that idle-class processes used: they give the processor up to the
    units, so it does not count against a step up (cpu - idle_cpu under cpu_lo). The step down judges all of `cpu`:
    the VLM on Windows shares the host with them whatever their class in the VM."""
    if free_mb is None:
        return ceiling
    new = ceiling
    swap = swap_mb or 0
    low = free_mb if low_mb is None else min(free_mb, low_mb)
    severe, down, up = ((AWAY_SEVERE_FREE_MB, AWAY_DOWN_FREE_MB, AWAY_UP_FREE_MB) if away
                        else (SEVERE_FREE_MB, DOWN_FREE_MB, UP_FREE_MB))
    # Faults are memory pressure only while Windows is short: with free RAM over the step-up line throughout,
    # nothing is being squeezed out to disk (12-14: 88 of the last 137 fault cuts came with over 2000 MB free).
    thrash = (faults or 0) if low <= up else 0
    if low < severe or swap > SEVERE_SWAP_MB or thrash > FAULTS_DOWN * 2:
        new = min(ceiling - 2, ceiling // 2)
    elif low < down or (cpu or 0) > cpu_hi or swap > SWAP_DOWN_MB or thrash > FAULTS_DOWN:
        new = ceiling - 2
    elif free_mb > up and (100 if cpu is None else cpu - idle_cpu) < cpu_lo and swap <= SWAP_HOLD_MB \
            and (faults or 0) <= FAULTS_HOLD and (running is None or running >= ceiling - IDLE_SLACK):
        new = ceiling + 2
    return max(lo, min(hi, new))


def faults_for_step(faults, prev):
    """The faults reading the ceiling step may act on: one over FAULTS_DOWN cuts only when the probe before it was over
    too, else it is held at FAULTS_DOWN (no cut, but still over FAULTS_HOLD, so a step up waits). Same shape as the
    one-probe CPU rule. Spikes are mostly one reading (12-16 log, 159 cuts caused by faults alone, free over the down
    line, cpu <= 90, swap <= 10): 120 of the 124 with a next reading within 5 min dropped to <= 1500 again; a large
    model file read through a memory map counts as hard faults (73789/s at 11:51:28 with 1551 MB free)."""
    if faults is not None and faults > FAULTS_DOWN and not (prev is not None and prev > FAULTS_DOWN):
        return FAULTS_DOWN
    return faults


def desktop_idle_minutes(text, now):
    """Whole minutes since the desktop's last keyboard or mouse input, or None when the reading does not say. `text`
    is what IDLE_CMD prints: "<UTC epoch> <seconds idle>", refreshed every ~20 s in the owner's own session (quser's
    idle column never moves there), then GUARD_MARK if the game guard's flags stand (a controller game or a video makes no
    input): 0, someone is there. A stamp over IDLE_STALE_S from `now` is a dead loop's, so None."""
    parts = (text or "").split()
    if GUARD_MARK in parts:
        return 0
    if len(parts) != 2 or not all(x.isdigit() for x in parts):
        return None
    stamp, idle = map(int, parts)
    return idle // 60 if abs(now - stamp) <= IDLE_STALE_S else None


def is_away(idle_min, busy_why, threshold=None):
    """Whether the owner is away: no input for `threshold` (AWAY_IDLE_MIN) minutes or more and the
    desktop not busy (`busy_why` None: no game, pending game, video or 3D). An unknown reading is not away."""
    threshold = AWAY_IDLE_MIN if threshold is None else threshold
    return idle_min is not None and idle_min >= threshold and busy_why is None


def return_plan(free_mb, running, ceiling, each_mb, lo=8, down_mb=None):
    """(new ceiling, units to end) when the owner is back, Windows has `free_mb` free and `running` unit
    children run under `ceiling`, each holding about `each_mb`. The normal step-down line (DOWN_FREE_MB) is
    the reserve: the units that fit are the running ones plus the (negative: minus) whole units of `each_mb`
    that free_mb is over it. The ceiling goes there at once (never over `ceiling`, never under `lo`); the
    units beyond it are ended. No figure for free or running: ceiling unchanged, none ended."""
    if free_mb is None:
        return ceiling, 0
    down = DOWN_FREE_MB if down_mb is None else down_mb
    spare = int((free_mb - down) // max(1, each_mb))
    if running is None:
        return max(lo, min(ceiling, ceiling + spare)), 0
    fit = running + spare
    return max(lo, min(ceiling, fit)), max(0, running - max(0, fit))


def newest_units(units, n):
    """The pids of the `n` newest of `units` [(pid, started)]."""
    return [pid for _, pid in sorted(((t, pid) for pid, t in units), reverse=True)[:max(0, n)]]


#: After VM swap steps the ceiling down it does not step up again for SWAP_COOL seconds, and never while
#: the VM's own MemAvailable is under FLOOR + VM_UP_UNITS units (11-21 18:03-18:11: swap 118 MB/min
#: stepped 18 -> 16, swap read 0 for two probes, it climbed 16 -> 22 in six minutes as the new units grew
#: to 700-900 MB each, then 357 MB/min swap halved it to 11). CT_SWAP_COOL / CT_VM_UP_UNITS override.
SWAP_COOL = int(os.environ.get("CT_SWAP_COOL") or 1800)
VM_UP_UNITS = int(os.environ.get("CT_VM_UP_UNITS") or 4)


#: CT_VM_UP_UNITS set: the old fixed reserve (that many units) instead of the measured one.
VM_UP_FIXED = bool(os.environ.get("CT_VM_UP_UNITS"))
#: Peak resident bytes of finished units (the unit's own and its reaped children's: wait4's ru_maxrss),
#: the last PEAK_KEEP per kind (edition_queue.mem_kind: pool, paper and reader/series, e.g. "listener
#: listener jumbo", "read times GaleTimes1935UKEnglish"). Measured history survives restarts: load_peaks()
#: (the queue's `run`) reads them from peaks_path() and from then on record_peak saves them (atomically,
#: at most every PEAKS_SAVE seconds); until it is called (tests, other tools) they stay in memory.
PEAK_KEEP = 50
PEAKS = {}
PEAKS_SAVE = 60
_peaks_saving = False
_peaks_saved = 0.0


def peaks_path():
    """Beside the queue's other state (overruns.json, ask_yield.json); HOME read at call time."""
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "mem_peaks.json"


def load_peaks(path=None, peaks=None):
    """Fill `peaks` (PEAKS) from the saved file (missing or bad: nothing) and, for PEAKS, turn saving on."""
    global _peaks_saving
    peaks = PEAKS if peaks is None else peaks
    try:
        data = json.loads(Path(path or peaks_path()).read_text())
        for kind, vals in data.items():
            vals = [int(v) for v in vals if int(v) > 0]
            if vals:
                peaks[str(kind)] = collections.deque(vals, maxlen=PEAK_KEEP)
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    if peaks is PEAKS:
        _peaks_saving = True


def save_peaks(path=None, peaks=None):
    """Write `peaks` (PEAKS) as JSON, whole; False when it could not."""
    path = Path(path or peaks_path())
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        json_merge.write_atomic(path, json.dumps({k: list(v) for k, v in (PEAKS if peaks is None else peaks).items()}), sync=False)
        return True
    except OSError:
        return False


def record_peak(kind, peak, peaks=None):
    """Remember one finished unit's peak resident bytes under its kind."""
    global _peaks_saved
    if peak and peak > 0:
        (PEAKS if peaks is None else peaks).setdefault(kind, collections.deque(maxlen=PEAK_KEEP)).append(int(peak))
        if peaks is None and _peaks_saving and time.monotonic() - _peaks_saved >= PEAKS_SAVE:
            _peaks_saved = time.monotonic()
            save_peaks()


def _high(values):
    """The 90th percentile of `values` (a peak a unit of the kind mostly stays under), None when empty."""
    v = sorted(values)
    return v[int(0.9 * (len(v) - 1))] if v else None


#: A kind's own peaks count once it has this many; fewer, its pool's (the kind's first word) stand in.
KIND_MIN = 3


def expected_peak(kind, peaks=None):
    """What a unit of `kind` is expected to peak at: its kind's recent peaks (KIND_MIN or more), else the
    higher of its pool's (kinds sharing the first word: "listener jumbo", "listener") and its own
    highest, else every kind's, else UNIT (no history). A pool mixes readers of very different size (Listener pages ~0.3 GB beside
    Jumbo/TLS solution reads over 1 GB), so the finer kind is asked first."""
    peaks = PEAKS if peaks is None else peaks
    own = peaks.get(kind) or ()
    if len(own) >= KIND_MIN:
        return _high(own)
    pool = kind.split(" ", 1)[0]
    near = _high([x for k, d in peaks.items() if k.split(" ", 1)[0] == pool for x in d])
    if near is not None:
        return max(near, max(own, default=0))  # never under a peak this kind already reached
    return _high([x for d in peaks.values() for x in d]) or UNIT


def _peak_list(kind, peaks):
    """The recorded peaks a unit of `kind` is drawn from, same fallback as expected_peak: its own (KIND_MIN
    or more), else its pool's plus its own, else every kind's, else [UNIT] (no history)."""
    own = list(peaks.get(kind) or ())
    if len(own) >= KIND_MIN:
        return own
    pool = kind.split(" ", 1)[0]
    near = [x for k, d in peaks.items() if k.split(" ", 1)[0] == pool for x in d]
    if near:
        return near + own
    return [x for d in peaks.values() for x in d] or [UNIT]


#: The step-up reserve's measurements (up_reserve), taken by the ceiling controller at each probe:
#: DROPS, how far the low of MemAvailable in the DROP_SPAN seconds after a probe fell under its low in the
#: DROP_SPAN seconds up to it, while the ceiling stood still (bytes, the last DROP_KEEP; a step up is held to
#: that same low water: low_water, note_avail; saved as "low_drops"); UNIT_DROPS, the same fall of MemAvailable with
#: the memory the queue's other processes hold added back (queue_held: the plan fork and its per-paper children,
#: another slice's queue), so it is the swing of the units and the page cache alone (saved as "unit_drops"; DROPS,
#: which has a plan fork starting in it, is not mixed into it: it stands in only until UNIT_DROPS and PLANNER have
#: DROP_MIN readings each, or where they cannot be measured); PLANNER, what those other processes held at each
#: probe that found any (bytes, the last DROP_KEEP; "planner"); and STEADY, {kind: resident bytes of its running units as each probe
#: found them, the last STEADY_KEEP}: a probe meets a unit at a random age, so their mean is what a unit of the kind
#: holds averaged over its life, which is what one more slot costs the pool. All survive restarts in pool_path()
#: once load_pool() (the queue's `run`) turned saving on.
#: DROP_SPAN is ten minutes: a new unit is grown within ~140 s, and a step that proves wrong is undone only
#: as running units end (most within 10 min). CT_VM_DROP_SPAN overrides.
#: Measured 11-26 over 216 ten-minute windows at a held ceiling of 13-14 units (full_pass.log): the fall was
#: median 623, p90 1880, p95 2196, p99 2765, max 3281 MB (the plan fork alone comes and goes with 2.4 GB),
#: while the reserve then in force (every unit to its peak at once) asked 7404 MB at the median. Until
#: DROP_MIN falls are measured the reserve uses DROP_DEFAULT, just over that p99. 12-14/15 (217 held step ups
#: in 24 h, 75 of 384 slot-hours lost): 78% of the reserve was the fall's p95 (median 4.2 GB), scaled by the pool's
#: growth, though a plan was alive in 65% of the held probes and its fork and per-paper children (1.5-2 GB resident
#: each, mostly pages shared with the queue) start and end every few minutes: DROPS measured them as the units'
#: swing, scaled by the unit count they do not follow. Windows of a plan alive cannot be left out (they are most of
#: them), so the planner's own memory is taken out of MemAvailable at each probe and charged once, at its size.
RESERVE_Q = 0.95
DROP_SPAN = int(os.environ.get("CT_VM_DROP_SPAN") or 600)
DROP_KEEP = 500
DROP_MIN = 30
DROP_DEFAULT = 2800 << 20
STEADY_KEEP = 200
DROPS = collections.deque(maxlen=DROP_KEEP)
UNIT_DROPS = collections.deque(maxlen=DROP_KEEP)
JOINT_DROPS = collections.deque(maxlen=DROP_KEEP)
PLANNER = collections.deque(maxlen=DROP_KEEP)
STEADY = {}
_pool_saving = False
_pool_saved = 0.0


def pool_path():
    """Beside mem_peaks.json; HOME read at call time."""
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "mem_pool.json"


def load_pool(path=None, drops=None, steady=None, unit_drops=None, planner=None, joint=None):
    """Fill `drops` (DROPS), `steady` (STEADY), `unit_drops` (UNIT_DROPS) and `planner` (PLANNER) from the saved
    file (missing or bad: nothing) and, for the module's own, turn saving on."""
    global _pool_saving
    own = drops is None and steady is None and unit_drops is None and planner is None and joint is None
    joint = JOINT_DROPS if joint is None else joint
    drops = DROPS if drops is None else drops
    steady = STEADY if steady is None else steady
    unit_drops = UNIT_DROPS if unit_drops is None else unit_drops
    planner = PLANNER if planner is None else planner
    try:
        data = json.loads(Path(path or pool_path()).read_text())
        drops.extend(int(v) for v in data.get("low_drops") or () if int(v) >= 0)
        unit_drops.extend(int(v) for v in data.get("unit_drops") or () if int(v) >= 0)
        planner.extend(int(v) for v in data.get("planner") or () if int(v) > 0)
        joint.extend(int(v) for v in data.get("joint_drops") or () if int(v) >= 0)
        for kind, vals in (data.get("steady") or {}).items():
            vals = [int(v) for v in vals if int(v) > 0]
            if vals:
                steady[str(kind)] = collections.deque(vals, maxlen=STEADY_KEEP)
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    if own:
        _pool_saving = True


def save_pool(path=None, drops=None, steady=None, unit_drops=None, planner=None, joint=None):
    """Write `drops`, `steady`, `unit_drops` and `planner` (the module's own by default) as JSON, tmp + replace;
    False when it could not."""
    path = Path(path or pool_path())
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        held = {"low_drops": list(DROPS if drops is None else drops),
                "unit_drops": list(UNIT_DROPS if unit_drops is None else unit_drops),
                "planner": list(PLANNER if planner is None else planner),
                "joint_drops": list(JOINT_DROPS if joint is None else joint),
                "steady": {k: list(v) for k, v in (STEADY if steady is None else steady).items()}}
        json_merge.write_atomic(path, json.dumps(held), sync=False)
        return True
    except OSError:
        return False


def queue_pids(proc="/proc", me=None):
    """The pids of the queue's other processes on this host: every `edition_queue.py run` but `me` (default: this
    one), that is the plan fork (a fork keeps its parent's command line) and the per-paper children it plans in,
    another slice's queue while it hands its units over (not the `timeout` that wraps one: it holds nothing and is
    there whether or not a plan runs). None when `proc` cannot be listed (no /proc: macOS)."""
    me = os.getpid() if me is None else me
    try:
        names = os.listdir(proc)
    except OSError:
        return None
    out = []
    for name in names:
        if not name.isdigit() or int(name) == me:
            continue
        try:
            with open(f"{proc}/{name}/cmdline", "rb") as f:
                argv = f.read().split(b"\0")
        except OSError:
            continue
        if os.path.basename(argv[0]).startswith(b"python") and any(
                a.endswith(b"edition_queue.py") and argv[i + 1:i + 2] == [b"run"] for i, a in enumerate(argv)):
            out.append(int(name))
    return out


def private_bytes(pid, proc="/proc"):
    """What `pid` holds that no other process shares (smaps_rollup's Private_Clean + Private_Dirty): the memory
    its end gives back to MemAvailable (pages it shares with the queue stay with the queue, which RSS would
    count again: a plan fork is 1.5 GB resident and ~0.4 GB private). 0 when it is gone, None when it cannot be
    read."""
    try:
        with open(f"{proc}/{pid}/smaps_rollup") as f:
            text = f.read()
    except ProcessLookupError:
        return 0
    except OSError:
        return 0 if not os.path.exists(f"{proc}/{pid}") else None  # (gone, or a kernel without smaps_rollup)
    total, found = 0, False
    for line in text.splitlines():
        key, _, rest = line.partition(":")
        if key in ("Private_Clean", "Private_Dirty"):
            try:
                total += int(rest.split()[0]) << 10
                found = True
            except (ValueError, IndexError):
                return None
    return total if found else None


def queue_held(proc="/proc", me=None):
    """(bytes the queue's other processes (queue_pids) hold privately, how many of them) now; None when it cannot
    be measured (no /proc, a process unreadable): the caller then takes it for nothing known, never for zero."""
    pids = queue_pids(proc, me)
    if pids is None:
        return None
    total = 0
    for pid in pids:
        n = private_bytes(pid, proc)
        if n is None:
            return None
        total += n
    return total, len(pids)


def record_planner(size, planner=None):
    """Remember what the queue's other processes held at a probe that found one (`size` bytes, over 0); saves the
    pool file under the same rule as record_steady."""
    global _pool_saved
    if size and size > 0:
        (PLANNER if planner is None else planner).append(int(size))
        if planner is None and _pool_saving and time.monotonic() - _pool_saved >= PEAKS_SAVE:
            _pool_saved = time.monotonic()
            save_pool()


def note_avail(history, now, avail, ceiling, drops=None, span=None, full=True, past=None):
    """One probe's MemAvailable (`avail` bytes; None: nothing) at `ceiling`, added to `history` (the
    caller's deque of (time, avail, ceiling, full)). Each probe now `span` (DROP_SPAN) seconds old leaves
    history and, when every probe within `span` after it ran at its ceiling and they reach at least half the
    span, records in `drops` (DROPS) how far the low of the span after it fell under the low of the span
    up to and including it (0: it did not): the low water, which is what a step up is later held to
    (low_water), so what is measured and what is charged are the same thing. Measuring from the probe's own
    reading instead charged a fall begun at a crest against a reading that may already be in a trough
    (12-15: 4-5 GB charged against a pool whose reading sat 1-3 GB under its recent mean). `past` (a deque the
    caller keeps; None: none) holds the probes that left history, newest last, for the span before; without
    it the low water is the probe's own reading, the old fall (an upper bound of this one). A window the
    ceiling moved in says what the step did, not how the pool swings, and is left out; so is one begun on a
    pool that was not `full` (running units more than IDLE_SLACK under the ceiling, as after a re-exec's
    plan): its fall is the pool refilling (11-26 20:29: 4-5.8 GB in 5 min after a re-exec), which up_reserve
    charges by the empty slots instead. (What else is on the VM is not left out here but added back to `avail` by
    the caller, for UNIT_DROPS: the queue's plan fork starts and ends in most windows, so leaving those windows out
    would leave none.)"""
    drops = DROPS if drops is None else drops
    span = DROP_SPAN if span is None else span
    if avail is None:
        return
    history.append((now, avail, ceiling, bool(full)))
    while history and now - history[0][0] >= span:
        t0, a0, c0, was_full = history.popleft()
        window = [(t, a, c) for t, a, c, _ in history if t - t0 <= span]
        if was_full and window and window[-1][0] - t0 >= span / 2 and all(c == c0 for _, _, c in window):
            before = min([a0] + [a for t, a in (past or ()) if t0 - t < span])
            drops.append(max(0, before - min(a for _, a, _ in window)))
        if past is not None:
            past.append((t0, a0))
            while past and t0 - past[0][0] >= span:
                past.popleft()


def note_joint(history, now, avail, base, ceiling, drops=None, span=None, full=True, past=None):
    """note_avail's fall, measured as a step up is charged: how far the low of the whole VM's MemAvailable (`avail`, the
    plan fork and its children in it) in the DROP_SPAN after a probe fell under the low of the span up to it with the
    queue's other processes' memory added back (`base`: the planless figure low_water holds a step up to). Recorded in
    `drops` (JOINT_DROPS) under note_avail's rules for which windows count. up_reserve charged the units' swing
    (UNIT_DROPS, plan left out) and the plan's whole p95 (PLANNER) on top: two 95% figures added, as though the plan
    fork's start always fell in the units' worst window; this is the one figure for both together, so a plan counts as
    often as it fell in a window (12-17: the whole VM's falls were p95 2415 MB, the units' alone 2008 MB, and 3872 MB
    was charged). `history` rows are (time, avail, base, ceiling, full), `past` rows (time, base)."""
    drops = JOINT_DROPS if drops is None else drops
    span = DROP_SPAN if span is None else span
    if avail is None or base is None:
        return
    history.append((now, avail, base, ceiling, bool(full)))
    while history and now - history[0][0] >= span:
        t0, a0, b0, c0, was_full = history.popleft()
        window = [(t, a, c) for t, a, _, c, _ in history if t - t0 <= span]
        if was_full and window and window[-1][0] - t0 >= span / 2 and all(c == c0 for _, _, c in window):
            before = min([b0] + [b for t, b in (past or ()) if t0 - t < span])
            drops.append(max(0, before - min(a for _, a, _ in window)))
        if past is not None:
            past.append((t0, b0))
            while past and t0 - past[0][0] >= span:
                past.popleft()


def low_water(window, now, current, span=None):
    """The low of the last `span` (DROP_SPAN) seconds, per figure: `current` is a tuple of this probe's
    figures (bytes, or None: not read) that goes onto `window` (the caller's deque of (time, figures)),
    which keeps only the span; returns the tuple of the lowest of each over the window, current included
    (a figure never read: None). A step up is held to this, not to the one reading: the reserve's fall is
    measured from the low of the span before a probe (note_avail)."""
    span = DROP_SPAN if span is None else span
    window.append((now, tuple(current)))
    while window and now - window[0][0] >= span:
        window.popleft()
    out = []
    for i in range(len(current)):
        vals = [f[i] for _, f in window if f[i] is not None]
        out.append(min(vals) if vals else None)
    return tuple(out)


def planless(figures, planner):
    """`figures` (bytes free, or None: not read) with what the queue's other processes hold (`planner`, queue_held's
    reading; None: not measured, nothing added) added back to each: the low water a step up is held to, without the
    plan. up_reserve charges the plan's p95 whole; a low read while a plan ran already lacked its memory,
    and with no plan running at the step nothing was taken off the charge, so it was counted twice for ten minutes
    after every plan (12-16 14:13-14:19: held at 6 units, 6338 MB at the low against 7511, 1518 MB of it the plan's)."""
    return tuple(f if f is None or planner is None else f + planner[0] for f in figures)


def pool_shrank(was, now, ended=False):
    """Whether the pool the lows of the last DROP_SPAN seconds were read in is bigger than the one a step up is now
    held to: the ceiling `was` at the last probe is over the one `now` (a cut), or units were ended to give
    Windows its room (`ended`, the owner's return). Those readings carry the memory of units that no longer run
    (12-16 09:37: 13 units cut to 6, the low of 6613 MB read among the 13 held the step up for 12 minutes while
    the pool, 8473 MB at its next 10-minute sample, had room for it), so low_water starts again from this probe."""
    return bool(ended) or (was is not None and now < was)


def window_mean(window, now, value, span=None):
    """The mean of `value` (this probe's reading, a number or None) and the readings of the last `span` (DROP_SPAN)
    seconds, as ints; `window` is the caller's deque of (time, reading) and keeps only the span. `value` None (not
    read now): None, so an unknown reading stays unknown. Windows' CPU figure is one short sample (12-15: scrapes
    20 ms apart return the same figure, 4 s apart a spread of 40-100% at a steady 47% busy VM), so the cut at 90 and the hold at 80
    are made on what the span's probes read together (at one ceiling: the caller starts the window again when it moves), as the memory low is."""
    span = DROP_SPAN if span is None else span
    if value is None:
        return None
    window.append((now, value))
    while window and now - window[0][0] >= span:
        window.popleft()
    return int(round(sum(v for _, v in window) / len(window)))


def record_steady(kind, rss, steady=None):
    """Remember what one running unit of `kind` held (resident bytes, it and its children) at a probe; saves
    the pool file (at most every PEAKS_SAVE seconds) once load_pool() turned saving on."""
    global _pool_saved
    if rss and rss > 0:
        (STEADY if steady is None else steady).setdefault(kind, collections.deque(maxlen=STEADY_KEEP)).append(int(rss))
        if steady is None and _pool_saving and time.monotonic() - _pool_saved >= PEAKS_SAVE:
            _pool_saved = time.monotonic()
            save_pool()


def steady_size(kind, steady=None, peaks=None):
    """What a unit of `kind` holds averaged over its life: the mean of its probe readings (KIND_MIN or
    more), else of its pool's (kinds sharing the first word), else of every kind's; with no reading at all,
    the mean of its recorded peaks (_peak_list: over what it holds on average, so the safe side). `kind`
    None: a unit of no known kind (one about to start), every kind's readings as the pool has them."""
    steady = STEADY if steady is None else steady
    own = list(steady.get(kind) or ()) if kind is not None else []
    if len(own) < KIND_MIN:
        pool = kind.split(" ", 1)[0] if kind is not None else None
        own = [x for k, d in steady.items() if k.split(" ", 1)[0] == pool for x in d] \
            or [x for d in steady.values() for x in d]
    if not own:
        own = _peak_list(kind or "", PEAKS if peaks is None else peaks)
    return sum(own) // len(own)


def _quantile(values, q):
    """The q-quantile of `values`, rounded up to a value that occurred."""
    v = sorted(values)
    return v[min(len(v) - 1, -int(-q * (len(v) - 1) // 1))]


class Reserve(tuple):
    """(bytes, parts text) as up_reserve returns it, plus `.swing` (the fall parts, swing and plan, bytes): the VM's step-up
    check wants all of it over FLOOR, the room's memory.high check only `bytes - swing`, its memory.max check
    all of it."""
    swing = 0


def _reserve(total, parts, swing=0):
    r = Reserve((total, parts))
    r.swing = swing
    return r


def up_reserve(running, adding, peaks=None, drops=None, steady=None, unit_drops=None, planner=None, held_now=None,
               joint=None):
    """(reserve bytes, parts text) a step up of `adding` units needs the VM to have free over FLOOR.

    Rule (the VM and room figures it is held against are their lows over DROP_SPAN, step_up_held's caller): a pool of units at a fixed ceiling is stationary (as one unit grows another ends and a small one
    starts), so what a step up costs is not every running unit's growth to its peak but these, each
    measured here and none assumed:
      new     `adding` x steady_size(None): what one more slot holds averaged over a unit's life (the
              controller counts as added every slot under the new ceiling with no unit in it yet, not
              only the step's own: fill_slots);
      young   how far the `running` units ([(kind, resident bytes)]) are, together, under the sum of their
              kinds' steady sizes (a pool just started, or stepped up a probe ago, has that growth still to
              come; a grown pool has none);
      swing   the RESERVE_Q (95%) quantile of UNIT_DROPS, how far the low of MemAvailable in the DROP_SPAN after
              a probe at a standing ceiling (the units, page cache, everything on the VM but the queue's own
              other processes, whose memory was added back: queue_held) fell under its low in the DROP_SPAN
              before it, scaled by (running + adding) / running, at most 2, as the larger pool swings more;
      plan    what the queue's other processes (the plan fork and its per-paper children) can still take: the
              RESERVE_Q quantile of PLANNER less `held_now` (what they hold this moment, which MemAvailable
              already lacks; 0 with none running), never scaled: a plan is the same size at any ceiling.
    With JOINT_DROPS measured (DROP_MIN, note_joint) swing and plan are one figure: the p95 of the whole VM's falls under the
    planless low, at least the units' own p95, with the pool's growth scaling the units' p95 only; plan is then 0.
    reserve = new + young + swing + plan. When the falls, or the planner's size, have fewer than DROP_MIN
    measurements, or `held_now` is None (could not be measured), the swing is the whole VM's (DROPS, else
    DROP_DEFAULT: the planner's falls in it, scaled with the pool) and there is no plan term: the safe side.
    It is a 95% figure on top of FLOOR, not a bound: the ceiling's swap and
    fault step-downs, the severe halving and the swap cool-down (ceiling_step, cool_after) are unchanged
    and catch the rest. With nothing measured at all, or CT_VM_UP_UNITS set, the old VM_UP_UNITS x UNIT."""
    peaks = PEAKS if peaks is None else peaks
    drops = DROPS if drops is None else drops
    steady = STEADY if steady is None else steady
    unit_drops = UNIT_DROPS if unit_drops is None else unit_drops
    planner = PLANNER if planner is None else planner
    joint = JOINT_DROPS if joint is None else joint
    if VM_UP_FIXED or not (any(peaks.values()) or any(steady.values()) or drops or unit_drops):
        return _reserve(VM_UP_UNITS * UNIT, f"fixed {VM_UP_UNITS} x {UNIT >> 20} MB units")
    n, n_new = len(running), max(1, adding)
    each = steady_size(None, steady, peaks)
    young = max(0, sum(steady_size(k, steady, peaks) for k, _ in running) - sum(rss for _, rss in running))
    split = len(unit_drops) >= DROP_MIN and len(planner) >= DROP_MIN and held_now is not None
    use = unit_drops if split else drops
    measured = len(use) >= DROP_MIN
    swing = _quantile(use, RESERVE_Q) if measured else DROP_DEFAULT
    swing = int(swing * min(2.0, (n + n_new) / n)) if n else swing
    plan = max(0, _quantile(planner, RESERVE_Q) - held_now) if split else 0
    both = split and len(joint) >= DROP_MIN
    if both:
        # One figure for the units' swing and the plan together (note_joint): the p95 of the falls of the whole VM under the
        # planless low, not the units' p95 plus the plan's p95. Never under the units' own p95 (a plan that falls in few windows
        # must not lower it); the growth of the pool scales the units' part only, as the plan is the same size at any ceiling.
        unit_q = _quantile(unit_drops, RESERVE_Q)
        fall_q = max(_quantile(joint, RESERVE_Q), unit_q)
        swing = int(fall_q + unit_q * (min(2.0, (n + n_new) / n) - 1)) if n else fall_q
        plan = 0
    total = n_new * each + young + swing + plan
    fall = (f"p{int(RESERVE_Q * 100)} fall in {DROP_SPAN} s of {len(use)} measured" if measured
            else f"default fall ({len(use)} of {DROP_MIN} measured)")
    if both:
        fall = (f"p{int(RESERVE_Q * 100)} fall in {DROP_SPAN} s of {len(joint)} measured, the plan fork and its children in it "
                f"(the units' own p{int(RESERVE_Q * 100)} {_quantile(unit_drops, RESERVE_Q) >> 20} MB)")
    elif split:
        fall = (f"{fall} (the queue's other processes left out) + {plan >> 20} MB for the plan fork and its children "
                f"(p{int(RESERVE_Q * 100)} of {len(planner)} readings {_quantile(planner, RESERVE_Q) >> 20} MB, {held_now >> 20} MB held now)")
    return _reserve(total, (f"{total >> 20} MB reserve: {n_new} new x {each >> 20} MB steady + {young >> 20} MB the {n} running "
                            f"are under their steady size + {swing >> 20} MB " + fall), swing + plan)


def fill_slots(cur, new, running):
    """The units a step up from `cur` to `new` lets start: the step's own and the slots under `cur` that
    `running` units (None or 0: unknown, the step alone) do not fill yet, whose memory MemAvailable has
    not been charged either."""
    return max(new - cur, new - running) if running else new - cur


def step_up_held(cur, new, now, cool_until, vm_avail, reserve=None, room=None):
    """Why a step up from `cur` to `new` is held, or None (not a step up, or nothing holds it): a swap
    cool-down still running (now < cool_until), or a memory figure too small. `reserve` is (bytes, parts
    text) from up_reserve; None: the old VM_UP_UNITS x UNIT. Each figure is held to its own line:
      VM    vm_avail (MemAvailable bytes; None: no figure): FLOOR + the whole reserve. FLOOR keeps the VM's
            kernel and other processes alive.
      room  (headroom_high, headroom_max) bytes of this room's cgroup (either None: no such limit), `room`
            None: no cgroup. Against memory.high, the throttle line where the steady pool must sit, the
            reserve less its fall swing (new + young) and no FLOOR (FLOOR means nothing to a cgroup). Against
            memory.max, the OOM line a 95% swing must still fit under, new + young + swing."""
    if new <= cur:
        return None
    if cool_until is not None and now < cool_until:
        return f"swap cool-down, {int(cool_until - now)} s left"
    size, parts = reserve if reserve is not None else (VM_UP_UNITS * UNIT, f"fixed {VM_UP_UNITS} x {UNIT >> 20} MB units")
    if vm_avail is not None and vm_avail < FLOOR + size:
        return f"VM has {vm_avail >> 20} MB available at its low of {DROP_SPAN} s, under {(FLOOR + size) >> 20} MB (floor {FLOOR >> 20} MB + {parts})"
    if room is not None:
        swing = min(size, getattr(reserve, "swing", 0)) if reserve is not None else 0
        high, mx = room
        if high is not None and high < size - swing:
            return f"room: {high >> 20} MB under high, needs {(size - swing) >> 20} MB ({parts})"
        if mx is not None and mx < size:
            return f"room: {mx >> 20} MB under max, needs {size >> 20} MB ({parts})"
    return None


def hold_step_up(cur, new, now, cool_until, vm_avail, reserve=None, room=None):
    """`new` unless it is a step up that step_up_held() holds; then `cur`."""
    return cur if step_up_held(cur, new, now, cool_until, vm_avail, reserve, room) else new


def cool_after(cur, new, swap_mb, now, cool_until):
    """The swap cool-down's end after a probe: now + SWAP_COOL when VM swap (over SWAP_DOWN_MB a minute)
    actually stepped the ceiling down (new < cur), else `cool_until` unchanged. 11-21 19:41-20:21: the
    ceiling sat at its floor of 8 for 40 min with nothing logged, each probe that read the swap-in of
    pages a past storm had pushed out starting the 30 min again though nothing could step down."""
    if new < cur and (swap_mb or 0) > SWAP_DOWN_MB:
        return now + SWAP_COOL
    return cool_until


def start_ceiling(stored, start, running=0):
    """The ceiling a queue starts at: `stored` (the file's) lowered to `start` (CEILING_START), or to the
    `running` units it took over from the image before it when those are more: they already hold their
    memory, so a ceiling at their count starts a unit only as one of them ends. Never over `stored`.
    11-22 03:10-04:10 UTC: four reloads in an hour each clamped 16-20 running units to a ceiling of 12 and
    the +2 ramp took 6-28 min to come back: 15.3 units on average under a ceiling of 18.
    CT_CEILING_START_KEEP=0 turns the running count off (always `start`)."""
    keep = running if os.environ.get("CT_CEILING_START_KEEP", "1") != "0" else 0
    return min(stored, max(start, keep or 0))


def clamp_ceiling_start(start=None, log=None, running=0, avail=None):
    """At a queue start: a stored ceiling file over start_ceiling() is lowered to it, so a relaunch with
    nothing running ramps up from `start` (CEILING_START) and a reload keeps what its `running` units
    already are; returns the line to log, or None."""
    start = CEILING_START if start is None else start
    path = os.path.expanduser(os.environ.get("CT_UNIT_CEILING_FILE") or CEILING_FILE)
    try:
        with open(path) as f:
            stored = int(f.read().split()[0])
    except (OSError, ValueError, IndexError):
        return None
    new = start_ceiling(stored, start, running)
    if avail is None:
        avail = available()
    if avail is not None:
        # Units that fit what is free over FLOOR, each at the measured steady size, on top of those running.
        try:
            each = steady_size(None) or UNIT
        except ZeroDivisionError:
            each = UNIT
        fit = max(running or 0, 1) + (0 if avail <= FLOOR else int((avail - FLOOR) // each))
        if fit < new:
            new = fit
    if stored <= new:
        return None
    try:
        with open(path, "w") as f:
            f.write(f"{new}\n")
    except OSError:
        return None
    if new < min(stored, start_ceiling(stored, start, running)):
        return f"ceiling: stored {stored} clamped to {new} at start, the {running} units taken over plus what {avail >> 20} MB available (floor {FLOOR >> 20} MB) holds"
    if new > start:
        return f"ceiling: stored {stored} clamped to {new} at start, the {running} units taken over (not {start}: they already run)"
    return f"ceiling: stored {stored} clamped to {start} at start (ramps up from there)"


#: The swap cool-down's end is kept beside the ceiling file (epoch seconds), so a reload or a new slice
#: goes on with it: 11-21 20:23 a slice restart ended a cool-down early and the ceiling left 8 at once.
def cool_path():
    return os.path.expanduser(os.environ.get("CT_UNIT_CEILING_FILE") or CEILING_FILE) + ".cool"


def cool_left(now=None, path=None):
    """Seconds of a stored swap cool-down still to run (0: none, unreadable, or longer than SWAP_COOL)."""
    try:
        with open(path or cool_path()) as f:
            left = float(f.read().split()[0]) - (time.time() if now is None else now)
    except (OSError, ValueError, IndexError):
        return 0
    return left if 0 < left <= SWAP_COOL else 0


def cool_store(seconds, now=None, path=None):
    try:
        with open(path or cool_path(), "w") as f:
            f.write(f"{(time.time() if now is None else now) + seconds:.0f}\n")
    except OSError:
        pass


_SWAP_SEEN = [None]


def swap_rate_now():
    """MB a minute swapped since the last call of this (None on the first)."""
    pages, now, last = swap_pages(), time.monotonic(), _SWAP_SEEN[0]
    _SWAP_SEEN[0] = (pages, now) if pages is not None else None
    if last is None or pages is None or now - last[1] < 1:
        return None
    return int((pages - last[0]) * 4 / 1024 * 60 / (now - last[1]))


PLAN_FORK_MIN = int(os.environ.get("CT_PLAN_FORK_MIN") or 3 << 30)


def vm_short(avail=None, swap_mb=None):
    """True when the VM is short of memory for an in-process plan: MemAvailable under PLAN_FORK_MIN or
    swap traffic over SWAP_DOWN_MB a minute (11-16: the OOM killer took a 2 GB plan child)."""
    avail = available() if avail is None else avail
    swap = swap_rate_now() if swap_mb is None else swap_mb
    return (avail is not None and avail < PLAN_FORK_MIN) or (swap or 0) > SWAP_DOWN_MB


def _win_free(host):
    import re
    try:
        out = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", host,
                              'powershell -NoProfile -c "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1KB)"'],
                             capture_output=True, text=True, timeout=20).stdout
        return int(re.sub(r"\D", "", out))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


#: The desktop's input-idle reading and, on lines after it, the game guard's flags (desktop_idle_minutes).
GUARD_MARK = "guard"
IDLE_STALE_S = 120
IDLE_CMD = (r"type C:\Users\micro\tools\idle.txt & (if exist D:\llm\game-guard.stopped echo  guard)"
            r" & (if exist D:\llm\config.game.yaml echo  guard)")


def _win_idle(host):
    """IDLE_CMD's output from the desktop, or None."""
    try:
        res = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", host, IDLE_CMD],
                             capture_output=True, text=True, timeout=20)
        return res.stdout
    except (OSError, subprocess.SubprocessError):
        return None


#: A desktop_busy verdict that says nothing of the owner: the desktop did not answer (or the probe raised).
UNSURE_WHY = ("desktop: not answering", "unknown (")


def _desktop_busy_why(host):
    """Why the desktop is busy (desktop_busy.busy: game, pending game, video, 3D, not answering), or None.
    A probe that raises reads as unsure, never as idle."""
    try:
        import desktop_busy
        return desktop_busy.busy([host])
    except Exception as e:  # any raise: unknown
        return f"unknown ({type(e).__name__})"


def _win_faults(host):
    """Windows hard page faults a second (Pages Input/sec, one 2 s sample), or None."""
    import re
    try:
        out = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", host,
                              "powershell -NoProfile -c \"[int](Get-Counter '\\Memory\\Pages Input/sec' "
                              "-SampleInterval 2).CounterSamples[0].CookedValue\""],
                             capture_output=True, text=True, timeout=30).stdout
        return int(re.sub(r"\D", "", out))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _win_cpu(url):
    import re
    import urllib.request
    try:
        text = urllib.request.urlopen(url, timeout=10).read().decode()
        vals = [float(x) for x in re.findall(r'cpu_util_percent\{core="\d+"\} ([\d.]+)', text)]
        return int(sum(vals) / len(vals)) if vals else None
    except (OSError, ValueError):
        return None


class CeilingController:
    """poll() never blocks: each EVERY seconds it starts a thread that probes (ssh, http), drops the
    page cache when Windows has under 3000 MB free, steps the ceiling file; poll() returns the log
    lines the thread left (only on a change, or a drop)."""

    def __init__(self, host, metrics, drop_cmd="", every=None):
        self.host, self.metrics, self.drop_cmd = host, metrics, drop_cmd
        self.every = every or int(os.environ.get("CT_CEILING_EVERY") or CEILING_EVERY)
        self.last = None
        self.thread = None
        self.lines = []
        self.swapped = None
        left = cool_left()  # (a cool-down the image before this one started goes on)
        self.oom_seen = None  # the room's oom_kill counter at the last probe (oom_after)
        self.cool_until = time.monotonic() + left if left else None  # no step up before this (monotonic) after VM swap stepped down
        self.kinds = {}  # {pid: slot} of the unit children running, given to poll() (their sizes are the reserve's growth)
        self.running = None  # unit children running, given to poll() by the queue (None: unknown)
        self.seen = collections.deque()  # (monotonic, MemAvailable, ceiling) of the probes of the last DROP_SPAN (note_avail)
        self.past = collections.deque()  # (monotonic, MemAvailable) of the probes that left `seen`, a DROP_SPAN back (note_avail)
        self.seen_units = collections.deque()  # `seen` and `past` of MemAvailable with the queue's other processes' memory added back
        self.past_units = collections.deque()
        self.seen_joint = collections.deque()  # (monotonic, MemAvailable, planless MemAvailable, ceiling, full) (note_joint)
        self.past_joint = collections.deque()
        self.cpus = collections.deque()  # (monotonic, Windows CPU %) of the last DROP_SPAN at the ceiling `cpu_at` (window_mean)
        self.cpu_at = None
        self.idles = collections.deque()  # (monotonic, idle-class CPU %) beside each of `cpus`
        self.prev_faults = None  # the last probe's raw faults reading (faults_for_step)
        self.lows = collections.deque()  # (monotonic, (VM MemAvailable, room headroom to high, to max)) of the last DROP_SPAN (low_water)
        self.low_at = None  # the ceiling at the last probe, and whether units were ended since (pool_shrank)
        self.ended_since = False
        self.away = False  # the owner is off the desktop: the Windows free lines are the small away ones (ceiling_step)
        self.away_lock = threading.Lock()
        self.unsure = 0  # probes in a row that could not say whether he is away (the idle file or the desktop did not answer)
        self.back = ""  # why the owner counts as back, for the log
        self.watch_last = None
        self.watch_thread = None
        self.ends = []  # (units to end, why) the queue takes with take_ends(): the newest unit children, for a game's room

    def _swap_rate(self):
        """MB a minute swapped in+out since the last probe (None on the first)."""
        pages, now, last = swap_pages(), time.monotonic(), self.swapped
        self.swapped = (pages, now) if pages is not None else None
        if last is None or pages is None or now <= last[1]:
            return None
        return int((pages - last[0]) * 4 / 1024 * 60 / (now - last[1]))

    def _run(self):
        # Every probe measures the reserve's inputs, whether or not it steps: how MemAvailable moves at a
        # standing ceiling, and what each running unit holds now.
        at = unit_ceiling()
        caps = room_caps()  # (the cgroup files are read once a tick, again after a cache drop's settle)
        limits, room_hr = _room_view(caps)
        vm = vm_available()
        avail, room_bound = bound_avail(vm, None if limits is None else limits[0] - limits[1])
        full = self.running is None or self.running >= at - IDLE_SLACK
        note_avail(self.seen, time.monotonic(), avail, at, full=full, past=self.past)
        # The units' own swing: the same fall with what the queue's other processes (a plan fork starting, a per-paper
        # child ending) hold added back, which does not grow with the ceiling; their size is noted for the plan term.
        # Not measurable (no /proc, a process unreadable): nothing noted, and up_reserve stays on the whole VM's falls.
        planner = queue_held()
        if planner is not None:
            note_avail(self.seen_units, time.monotonic(), None if avail is None else avail + planner[0], at,
                       drops=UNIT_DROPS, full=full, past=self.past_units)
            note_joint(self.seen_joint, time.monotonic(), avail, None if avail is None else avail + planner[0], at,
                       full=full, past=self.past_joint)
            if planner[1]:
                record_planner(planner[0])
        if pool_shrank(self.low_at, at, self.ended_since):
            self.lows.clear()
        self.low_at, self.ended_since = at, False
        low_water(self.lows, time.monotonic(), planless((vm,) + (room_hr or (None, None)), planner))
        for p, r in (tree_rss(list(self.kinds)) if self.kinds else {}).items():
            record_steady(self.kinds.get(p, ""), r)
        swap = self._swap_rate()
        away, returned = self._check_away()
        if returned:  # (the owner is back: units ended and the cache dropped before this step reads Windows)
            self._return()
        free = _win_free(self.host)
        low = free  # (the reading before a cache drop: logged, but the step is made on the settled one, below)
        faults = _win_faults(self.host)
        step_faults, self.prev_faults = faults_for_step(faults, self.prev_faults), faults
        idle_now = idle_class_share() if self.metrics else 0  # (measured just before the reading it is taken off)
        cpu_now = _win_cpu(self.metrics) if self.metrics else None
        if at != self.cpu_at:  # (readings from before a step say nothing of the load the new ceiling brings: the mean starts again)
            self.cpus.clear()
            self.idles.clear()
            self.cpu_at = at
        cpu = window_mean(self.cpus, time.monotonic(), cpu_now)
        idle_cpu = 0 if cpu is None else window_mean(self.idles, time.monotonic(), int(idle_now))
        if free is not None and free < drop_below_mb(away) and self.drop_cmd and not returned:
            try:
                subprocess.run(["sh", "-c", self.drop_cmd], stdin=subprocess.DEVNULL, capture_output=True, timeout=40)
            except (OSError, subprocess.SubprocessError):
                pass
            # Windows gets the VM's freed pages back over the next ~30-60 s (11-14 07:17: a drop read
            # 770 -> 1900 MB at once, 5-6 GB a minute on), so the step reads the settled figure.
            time.sleep(DROP_SETTLE)
            again = _win_free(self.host)
            self.lines.append(f"ceiling: win free {free} MB -> dropped cache -> {again} MB")
            free = again if again is not None else free
            caps = room_caps()
            limits, room_hr = _room_view(caps)
            vm = vm_available()
            avail, room_bound = bound_avail(vm, None if limits is None else limits[0] - limits[1])
            planner = queue_held()
        # What the step up is held to is the low of the last DROP_SPAN seconds (the reserve's fall is measured from it), with the
        # plan's own memory out of it (planless): the reserve charges the plan whole.
        vm_low, high_low, max_low = low_water(self.lows, time.monotonic(),
                                              planless((vm,) + (room_hr or (None, None)), planner))
        room_low = None if room_hr is None else (high_low, max_low)
        if free is None:
            return
        env = os.environ.get
        cur = unit_ceiling()
        lo = int(env("CT_CEILING_LO") or 8)
        if limits is not None:
            # The forced floor is no more units than the room holds: memory.high (no FLOOR: that is the VM's
            # figure, not a cgroup's), less what is not a
            # unit (the queue, its plan child: memory.current less the units' own), at the steady size each.
            units = sum(tree_rss(list(self.kinds)).values()) if self.kinds else 0
            nonunit = max(0, limits[1] - units)
            try:
                each = steady_size(None) or UNIT
            except ZeroDivisionError:
                each = UNIT
            lo = min(lo, max(1, (limits[0] - nonunit) // each))
        # The step reads Windows free after the cache drop has settled (`free`), not the dip before it: the drop gives the
        # VM's cache back by the end of DROP_SETTLE (12-14/15, 256 drops in 24 h: +906 MB at the median), a cut ends no unit and
        # leaves that memory to the VM's cache, and Windows free after the drop did not follow the unit count (-104 MB a
        # unit over 602 probes, 2.9 GB median at 8 and 2.7 at 12). 10 of the 43 cuts in 24 h came from the dip alone
        # (post-drop 1.1-6.4 GB, over the 1000 MB away line). A drop that does not cure leaves `free` low, so it still cuts.
        # One probe alone (the first after a step) is a point sample, not a mean: it can hold the ceiling, never cut it
        # (12-15 23:14: 11 -> 9 on the first 99% read after the step up). The next probe, CEILING_EVERY later, decides.
        step_cpu = min(cpu, int(env("CT_CEILING_CPU_HI") or 90)) if cpu is not None and len(self.cpus) < 2 else cpu
        new = ceiling_step(cur, free, step_cpu, lo, int(env("CT_CEILING_HI") or CEILING_HI),
                           int(env("CT_CEILING_CPU_HI") or 90), int(env("CT_CEILING_CPU_LO") or 80), swap,
                           step_faults, None, self.running, away, idle_cpu)
        # Step down: the VM under FLOOR, or the room over memory.high (throttling). The room is not held to FLOOR.
        if new >= cur and ((vm is not None and vm < FLOOR) or (room_hr is not None and room_hr[0] is not None and room_hr[0] < 0)):
            new = max(lo, cur - 2)
        now = time.monotonic()
        was = self.cool_until
        self.cool_until = cool_after(cur, new, swap, now, self.cool_until)
        kills = room_oom_kills()
        new, self.cool_until, killed = oom_after(cur, new, lo, self.oom_seen, kills, now, self.cool_until)
        if kills is not None:
            self.oom_seen = kills
        if killed:
            self.lines.append(f"ceiling: room OOM killer took {killed} unit(s) at {cur}; {cur} -> {new}, "
                              f"step-ups held {SWAP_COOL} s")
        if self.cool_until is not None and self.cool_until != was:
            cool_store(self.cool_until - now)
        reserve = None
        if new > cur:
            sizes = tree_rss(list(self.kinds)) if self.kinds else {}  # (read again: a cache drop slept DROP_SETTLE)
            rows = [(self.kinds.get(p, ""), r) for p, r in sizes.items()]
            # (The lows have the plan fork's and its children's memory added back, so none of it is taken off the plan term;
            # None: not measured, the lows are as read and so is the swing.)
            held_now = None if planner is None else 0
            reserve = up_reserve(rows, fill_slots(cur, new, len(sizes)), held_now=held_now)
            # A step the memory cannot hold whole is shortened to the largest one it can, not dropped: from a
            # low ceiling the first step fills every empty slot at once (1 -> 5 asked 4 units' room, 12-02
            # 00:03 UTC), so all-or-nothing held the queue at 1 unit with room for 3.
            while new > cur + 1 and step_up_held(cur, new, now, self.cool_until, vm_low, reserve, room_low):
                new -= 1
                reserve = up_reserve(rows, fill_slots(cur, new, len(sizes)), held_now=held_now)
        held = step_up_held(cur, new, now, self.cool_until, vm_low, reserve, room_low)
        if held is None and new == cur and swap and swap > SWAP_HOLD_MB and ceiling_step(
                cur, free, step_cpu, lo, int(env("CT_CEILING_HI") or CEILING_HI),
                int(env("CT_CEILING_CPU_HI") or 90), int(env("CT_CEILING_CPU_LO") or 80), 0, step_faults, None, self.running, away, idle_cpu) > cur:
            held = f"VM swap traffic {swap} MB/min, over {SWAP_HOLD_MB}"
        bound = f", room headroom {room_hr[0] >> 20} MB under high" if room_bound and room_hr and room_hr[0] is not None else ""
        if held:
            self.lines.append(f"ceiling: step up from {cur} held: {held}{bound} (win free {free} MB, cpu {cpu}% ({idle_cpu}% idle class), "
                              f"swap {swap} MB/min, faults {faults}/s)")
        new = hold_step_up(cur, new, now, self.cool_until, vm_low, reserve, room_low)
        if new != cur:
            path = os.path.expanduser(env("CT_UNIT_CEILING_FILE") or CEILING_FILE)
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w") as f:
                    f.write(f"{new}\n")
            except OSError as e:
                self.lines.append(f"ceiling: cannot write {path}: {e}")
                return
            self.lines.append(f"ceiling: win free {free} MB (low {low}) cpu {cpu}% ({idle_cpu}% idle class) swap {swap} MB/min "
                              f"faults {faults}/s{bound}{' (owner away)' if away else ''}"
                              f"{'' if cpu_now == cpu else f' (cpu now {cpu_now}%)'}: {cur} -> {new}")

    def _check_away(self):
        """(away now, the owner just came back). Reads the desktop's input-idle time and, once that is long
        enough, the desktop's verdict, and moves self.away under the lock, so the probe thread and the watcher
        never both act on one return. While away, one probe that cannot say (an ssh blip) holds the state;
        UNSURE_HOLD of them in a row count as back."""
        if not AWAY_ON:
            return False, False
        idle = desktop_idle_minutes(_win_idle(self.host), time.time())
        why = _desktop_busy_why(self.host) if idle is not None and idle >= AWAY_IDLE_MIN else None
        unsure = idle is None or bool(why and why.startswith(UNSURE_WHY))
        away = is_away(idle, why)
        with self.away_lock:
            was = self.away
            if unsure and was and self.unsure < UNSURE_HOLD - 1:
                self.unsure += 1
                return True, False
            self.unsure = self.unsure + 1 if unsure else 0
            self.away = away
        if away and not was:
            self.lines.append(f"owner away ({idle} min idle, no game): Windows keeps {AWAY_DOWN_FREE_MB} MB free, "
                              f"not {DOWN_FREE_MB}")
        elif was and not away:
            self.back = "no answer from the desktop" if unsure else (why or "keyboard or mouse used")
            return False, True
        return away, False

    def _return(self):
        """The owner is back: the normal ceiling at once, the newest units ended until the running ones fit
        the normal reserve (the queue ends them: take_ends), then the cold-cache drop. Up to RETURN_ROUNDS
        times while Windows is still under its step-down line."""
        self.lines.append(f"PC busy ({self.back}): Windows gets its memory room again")
        for _ in range(RETURN_ROUNDS):
            free = _win_free(self.host)
            cur = unit_ceiling()
            try:
                each = (steady_size(None) or UNIT) >> 20
            except ZeroDivisionError:
                each = UNIT >> 20
            lo = int(os.environ.get("CT_CEILING_LO") or 8)
            new, n_end = return_plan(free, self.running, cur, each, lo)
            if new != cur:
                path = os.path.expanduser(os.environ.get("CT_UNIT_CEILING_FILE") or CEILING_FILE)
                try:
                    with open(path, "w") as f:
                        f.write(f"{new}\n")
                    self.lines.append(f"owner back: ceiling {cur} -> {new} at once (win free {free} MB)")
                except OSError as e:
                    self.lines.append(f"ceiling: cannot write {path}: {e}")
            if n_end:
                self.ended_since = True
                target = max(0, (self.running or 0) - n_end)
                self.ends.append((n_end, f"win free {free} MB, units hold ~{each} MB each"))
                until = time.monotonic() + RETURN_WAIT
                while time.monotonic() < until and (self.running is None or self.running > target):
                    time.sleep(1)  # (the queue's TERM, then the units' exit: seconds)
            if self.drop_cmd:
                try:
                    subprocess.run(["sh", "-c", self.drop_cmd], stdin=subprocess.DEVNULL, capture_output=True, timeout=40)
                except (OSError, subprocess.SubprocessError):
                    pass
                time.sleep(DROP_SETTLE)
            again = _win_free(self.host)
            self.lines.append(f"owner back: win free {free} -> {again} MB after "
                              f"{'ending ' + str(n_end) + ' units and ' if n_end else ''}the cache drop")
            if again is None or again >= DOWN_FREE_MB or not n_end:
                return

    def take_ends(self):
        """(n, why): the unit children to end now for the owner's return, summed; (0, "") when none."""
        out, self.ends = self.ends, []
        return sum(n for n, _ in out), "; ".join(w for _, w in out)

    def _watch(self):
        away, returned = self._check_away()
        if returned:
            self._return()

    def poll(self, now=None, running=None, kinds=None):
        now = time.monotonic() if now is None else now
        self.running = running
        self.kinds = dict(kinds or {})
        # While away, the idle time is read every AWAY_WATCH_EVERY seconds (one cheap ssh), not every `every`: a return
        # must reach the units in under a minute, not two.
        if self.away and AWAY_ON and (self.watch_thread is None or not self.watch_thread.is_alive()) \
                and (self.watch_last is None or now - self.watch_last >= AWAY_WATCH_EVERY):
            self.watch_last = now
            self.watch_thread = threading.Thread(target=self._watch, daemon=True)
            self.watch_thread.start()
        if (self.thread is None or not self.thread.is_alive()) and (self.last is None or now - self.last >= self.every):
            self.last = now
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
        out, self.lines = self.lines, []
        return out


def ceiling_controller(metrics=None):
    """A CeilingController from the env, or None (off: the Mac). `metrics` is the default URL."""
    host = os.environ.get("CT_CEILING_HOST")
    if host is None:
        host = (os.environ.get("CT_YIELD_HOSTS", "").split() or [""])[0]
    if host.strip() in ("", "0"):
        return None
    return CeilingController(host.strip(), os.environ.get("CT_CEILING_METRICS") or metrics,
                             # (the ceiling's own command frees only cache not used lately: the full drop, every
                             # ~2 min, had every unit read its models and files off the disk again, 12-05)
                             (os.environ.get("CT_CEILING_DROP_CACHE")
                              or os.environ.get("CT_GAME_DROP_CACHE", "")).strip())


def pressure():
    """The memory PSI's full avg10, or None when it cannot be read (macOS)."""
    try:
        with open(os.environ.get("CT_PSI_PATH") or "/proc/pressure/memory") as f:
            for line in f:
                if line.startswith("full "):
                    return float(dict(p.split("=") for p in line.split()[1:])["avg10"])
    except (OSError, ValueError, KeyError):
        pass
    return None


def calm(reader=None):
    """True unless the memory pressure is over psi_max(); no figure, no gate."""
    now = (reader or pressure)()
    return now is None or now <= psi_max()


_ROOM_CACHE = [0.0, None]
ROOM_CACHE_S = 1.0


def available():
    """MemAvailable (vm_available) bounded by the room's cgroup headroom (room_headroom, cached
    ROOM_CACHE_S seconds so a start walk reads the files once, not once a unit)."""
    return bound_avail(vm_available(), cached_headroom())[0]


def cached_headroom():
    """room_headroom, read at most once in ROOM_CACHE_S seconds."""
    now = time.monotonic()
    if now - _ROOM_CACHE[0] >= ROOM_CACHE_S:
        _ROOM_CACHE[:] = [now, room_headroom()]
    return _ROOM_CACHE[1]


def vm_available():
    try:
        with open(os.environ.get("CT_MEMINFO") or "/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
    except OSError:
        pass
    try:
        return sum(_sysctl(k) for k in _MAC) * _sysctl("hw.pagesize")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def room_headroom(root="/sys/fs/cgroup", proc_cgroup="/proc/self/cgroup"):
    """Bytes this room can still grow (room_limits): limit less current, or None."""
    lim = room_limits(root, proc_cgroup)
    return None if lim is None else lim[0] - lim[1]


def _room_view(caps):
    """(limits, room) from room_caps' (high, max, current): `limits` is room_limits' (limit, current) or
    None, `room` is step_up_held's (headroom_high, headroom_max) or None (no cgroup figures)."""
    if caps is None:
        return None, None
    high, mx, cur = caps
    limit = high if high is not None else mx
    limits = None if limit is None else (limit, cur)
    return limits, (None if high is None else high - cur, None if mx is None else mx - cur)


def room_limits(root="/sys/fs/cgroup", proc_cgroup="/proc/self/cgroup"):
    """(limit, current) of room_caps with limit = memory.high, else memory.max; None when neither is finite."""
    caps = room_caps(root, proc_cgroup)
    return _room_view(caps)[0]


def room_path(root="/sys/fs/cgroup", proc_cgroup="/proc/self/cgroup"):
    """This process's cgroup directory: the one /proc/self/cgroup names under `root`, else `root` itself.
    The one place the room's group is found (room_caps and room_oom_kills read its files)."""
    rel = ""
    try:
        with open(proc_cgroup) as f:
            for line in f:
                parts = line.rstrip("\n").split(":", 2)
                if len(parts) == 3 and parts[0] == "0":
                    rel = parts[2]
                    break
    except OSError:
        pass
    path = os.path.join(root, rel.lstrip("/"))
    return path if os.path.isdir(path) else root


def room_oom_kills(root="/sys/fs/cgroup", proc_cgroup="/proc/self/cgroup"):
    """The `oom_kill` counter of the room's memory.events (processes the kernel's memory-cgroup OOM killer has
    taken, ever), or None when unreadable."""
    try:
        with open(os.path.join(room_path(root, proc_cgroup), "memory.events")) as f:
            for line in f:
                key, _, val = line.partition(" ")
                if key == "oom_kill":
                    return int(val)
    except (OSError, ValueError):
        pass
    return None


def oom_after(cur, new, lo, seen, kills, now, cool_until):
    """(new ceiling, cool_until, kills since `seen`) after a probe that read the room's oom_kill counter as
    `kills` (`seen`: the last reading, None at the first: nothing to compare). A rise means the reserve
    under-sized the room's fall: the ceiling goes one unit under `cur` (where it stood at the kill; never under
    `lo`, never above the step `new` already takes), and step-ups are held SWAP_COOL (the swap cool-down's span,
    the same cool_until) from now. No rise: both unchanged."""
    if seen is None or kills is None or kills <= seen:
        return new, cool_until, 0
    return min(new, max(lo, cur - 1)), now + SWAP_COOL, kills - seen


def room_caps(root="/sys/fs/cgroup", proc_cgroup="/proc/self/cgroup"):
    """(high, max, current) bytes of this process's cgroup (None for a limit that is "max"/absent), or None
    when memory.current is unreadable or no finite limit is found. memory.high is the throttle line, memory.max
    the OOM line (no swap). (limit, current) bytes of this process's cgroup, or None. Headroom is limit - current: bytes this process's own cgroup (v2) can still grow before the kernel throttles it, or None: its
    memory.high (memory.max when high is "max") less memory.current. The group is the one /proc/self/cgroup
    names, under `root`; when that path does not exist, `root` itself. None when no finite limit is found
    (then the VM's MemAvailable is the only figure). The host puts each room in a group, and the VM's
    MemAvailable reads ~10 GB free while the room is already at its memory.high: its whole process tree stalls
    there (PSI 48%). memory.current already counts the queue, its units and the plan child; current here is
    memory.current less reclaimable() cache."""
    path = room_path(root, proc_cgroup)

    def read(name):
        try:
            with open(os.path.join(path, name)) as f:
                text = f.read().strip()
            return None if text == "max" else int(text)
        except (OSError, ValueError):
            return None

    high, mx = read("memory.high"), read("memory.max")
    current = read("memory.current")
    if (high is None and mx is None) or current is None:
        return None
    return high, mx, max(0, current - reclaimable(path))


def reclaimable(path):
    """Bytes of the cgroup at `path` its own memory.high reclaim frees before it throttles: page cache and
    reclaimable slab, less half the active page cache kept back as working set (re-reading it would cost disk).
    memory.current counts that cache; it only grows while the queue reads ledgers and page images, so a
    headroom of limit - current ratcheted the unit ceiling down to 1 with anon at 1.8 GB of a 10.5 GB high
    (12-02: file 4.8 GB of current 7.0 GB). 0 when memory.stat is missing."""
    stat = {}
    try:
        with open(os.path.join(path, "memory.stat")) as f:
            for line in f:
                key, _, value = line.partition(" ")
                if value.strip().isdigit():
                    stat[key] = int(value)
    except OSError:
        return 0
    return (stat.get("inactive_file", 0) + stat.get("active_file", 0) // 2
            + stat.get("slab_reclaimable", 0))


def bound_avail(vm, headroom):
    """(figure, room_bound): the lesser of the VM's MemAvailable `vm` and the room's `headroom` (either may
    be None: not measured), and whether the room's is the binding one."""
    if headroom is None:
        return vm, False
    if vm is None or headroom < vm:
        return headroom, True
    return vm, False


def room(charged=0, reader=None, floor=FLOOR, unit=UNIT):
    """True if one more unit fits: what is available, less `charged` bytes
    for the units begun in this pass, stays above the floor with this
    one's `unit`, and (when `reader` is not injected) the memory pressure
    is under psi_max(). The floor is the machine's (it keeps the host's other
    work alive), so it is asked of MemAvailable only: the room's cgroup
    headroom must hold this unit and UNIT for a running one still growing.
    12-03: the floor taken off the headroom too left 3 of 11 slots empty with
    7.4 GB available."""
    if reader is not None:
        avail = reader()
        return avail is None or avail - charged >= floor + unit
    if not calm():
        return False
    vm, head = vm_available(), cached_headroom()
    return (vm is None or vm - charged >= floor + unit) and (head is None or head - charged >= UNIT + unit)


def short(base=0, avail=None, rss=None):
    """Why a long build should stop here, or None: what is available has
    fallen under FLOOR plus how far this process (and its children) has grown
    past `base` resident bytes, the size when it began. A build that goes on
    past that swaps, and the container's OOM killer takes it (rc 137, 11-03
    01:57: the lexicon chunks, 488s wall for 114s CPU) with its work half
    done; stopping clean lets a retry resume. No figure, no reason."""
    avail = available() if avail is None else avail
    if avail is None:
        return None
    if rss is None:
        rss = tree_rss([os.getpid()]).get(os.getpid(), base)
    need = FLOOR + max(0, rss - base)
    if avail < need:
        return f"{avail >> 20} MB available, under the {need >> 20} MB floor plus growth"
    return None


def tree_rss(pids, table=None):
    """{pid: resident bytes of it and its descendants} for each of `pids`
    found in `table` ([(pid, ppid, rss KiB)], else this host's ps)."""
    if table is None:
        try:
            out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,rss="], capture_output=True, text=True,
                                 check=True, timeout=10).stdout
            table = [tuple(int(f) for f in line.split()) for line in out.splitlines() if line.strip()]
        except (OSError, ValueError, subprocess.SubprocessError):
            return {}
    kids, rss = {}, {}
    for pid, ppid, kb in table:
        kids.setdefault(ppid, []).append(pid)
        rss[pid] = kb << 10
    out = {}
    for root in pids:
        if root not in rss:
            continue
        total, stack, seen = 0, [root], set()
        while stack:
            p = stack.pop()
            if p not in seen:
                seen.add(p)
                total += rss.get(p, 0)
                stack += kids.get(p, [])
        out[root] = total
    return out


def unit_costs(kinds, table=None):
    """{kind: bytes one more unit of it is charged}, from `kinds` ({pid:
    kind} of the running units): the largest measured, at least UNIT_MIN.
    A kind absent from the result is charged UNIT."""
    costs = {}
    for pid, size in tree_rss(list(kinds), table).items():
        costs[kinds[pid]] = max(costs.get(kinds[pid], UNIT_MIN), size)
    return costs


def load():
    try:
        return os.getloadavg()[0]
    except OSError:
        return None


#: The niceness of background work (the corpus job, the OCR, the burn, every
#: unit_queue unit: tools/unit_queue.py UNIT_NICE). Its threads take a core
#: only when nothing less nice wants it, so they cost the bridge and a shell
#: nothing, and foreground_load() leaves them out.
BACKGROUND_NICE = 19
#: foreground_load's samples of the run queue, and the gap between them.
FG_SAMPLES = 4
FG_GAP_S = 0.25


def runnable_by_nice(proc="/proc", skip=()):
    """{nice: threads runnable now} across `proc`, leaving out the threads of
    the pids in `skip`; None when it cannot be read (no /proc: macOS)."""
    counts = {}
    try:
        pids = [p for p in os.listdir(proc) if p.isdigit() and int(p) not in skip]
    except OSError:
        return None
    for pid in pids:
        try:
            tids = os.listdir(f"{proc}/{pid}/task")
        except OSError:
            continue
        for tid in tids:
            try:
                with open(f"{proc}/{pid}/task/{tid}/stat") as f:
                    stat = f.read()
            except OSError:
                continue
            fields = stat[stat.rfind(")") + 2:].split()
            try:
                if fields[0] == "R":
                    nice = int(fields[16])
                    counts[nice] = counts.get(nice, 0) + 1
            except (IndexError, ValueError):
                continue
    return counts


def foreground_load(sampler=None, samples=None, gap=None, sleep=time.sleep):
    """The run queue less background work: the mean, over FG_SAMPLES looks
    FG_GAP_S apart, of runnable threads niced under BACKGROUND_NICE (this
    process's own left out). None when the run queue cannot be read.

    This, not the load average, is what a nice-19 unit's start must answer
    to. The load average counts the nice-19 corpus job, OCR and burn too, so
    while they run it sits over any ceiling and a gate on it never opens
    (2026-10-13..15: the daily ratings, checks, minute and reports units went
    days without a slot at load 20-25 on 6 cores, of which nice 0 was ~3)."""
    sampler = sampler or (lambda: runnable_by_nice(skip=(os.getpid(),)))
    samples = FG_SAMPLES if samples is None else samples
    gap = FG_GAP_S if gap is None else gap
    seen = []
    for i in range(samples):
        if i:
            sleep(gap)
        counts = sampler()
        if counts is None:
            return None
        seen.append(sum(n for nice, n in counts.items() if nice < BACKGROUND_NICE))
    return sum(seen) / len(seen) if seen else None


def cpu_room(started=0, reader=None, cores=None, per_core=LOAD_PER_CORE):
    """True if the load average (reader's, else this host's), plus `started`
    units begun this pass, is under per_core x cores."""
    now = (reader or load)()
    cores = cores or os.cpu_count()
    return now is None or not cores or now + started < per_core * cores


#: idle_cores' window: it measures from the newest sample at least
#: IDLE_SPAN_S old (or, before there is one, the oldest at least IDLE_FIRST_S
#: old, sampling that long once when there is none), keeping IDLE_KEEP_S.
IDLE_SPAN_S = 10
IDLE_FIRST_S = 0.5
IDLE_KEEP_S = 60
#: Idle cores that must be left after a local unit starts (CT_IDLE_MIN overrides).
IDLE_MIN = float(os.environ.get("CT_IDLE_MIN") or 1)
_IDLE = collections.deque()  # (monotonic time, busy ticks, all ticks)


def stat_ticks(stat):
    """(busy, all) ticks since boot from /proc/stat's cpu line; busy leaves
    out idle and iowait."""
    f = [int(x) for x in stat.split("\n", 1)[0].split()[1:9]]
    return sum(f) - f[3] - f[4], sum(f)


def _read_stat():
    with open("/proc/stat") as fh:
        return fh.readline()


def idle_cores(reader=None, cores=None, clock=time.monotonic, samples=None, sleep=time.sleep):
    """Cores this host left idle over about the last IDLE_SPAN_S, from
    /proc/stat (reader: its first line), or None when it cannot be read."""
    samples = _IDLE if samples is None else samples
    cores = cores or os.cpu_count()
    try:
        def sample():
            return (clock(), *stat_ticks((reader or _read_stat)()))
        now = sample()
        while samples and now[0] - samples[0][0] > IDLE_KEEP_S:
            samples.popleft()
        if not any(now[0] - t >= IDLE_FIRST_S for t, _, _ in samples):
            samples.append(now)
            sleep(IDLE_FIRST_S)
            now = sample()
        old = [s for s in samples if now[0] - s[0] >= IDLE_SPAN_S]
        then = old[-1] if old else next(s for s in samples if now[0] - s[0] >= IDLE_FIRST_S)
        samples.append(now)
    except (OSError, ValueError, IndexError, StopIteration):
        return None
    total = now[2] - then[2]
    if total <= 0 or not cores:
        return None
    return cores * (1 - (now[1] - then[1]) / total)


def idle_room(started=0, reader=None, need=None):
    """True if the idle cores (reader's, else idle_cores()), less one for
    each local unit `started` this pass, still hold `need` (IDLE_MIN) for
    one more to start on. An unread figure gates nothing."""
    idle = (reader or idle_cores)()
    return idle is None or idle - started >= (IDLE_MIN if need is None else need)


#: The burn's plan, in the main checkout (CT_BURN_STATE overrides: tests run
#: ticks on a host whose own burn must not gate them), and the age past which
#: it is no burn's: the planner re-plans at every 300s pool checkpoint.
BURN_STATE = ".prereset.width"
BURN_STALE_S = 900


def burn_state(path=None, now=None):
    """The burn's last plan as a dict, or None when there is none, it cannot
    be read, or it is older than BURN_STALE_S."""
    try:
        path = Path(path or os.environ.get("CT_BURN_STATE") or gitio.live_checkout(strict=True) / BURN_STATE)
        if (now or time.time()) - path.stat().st_mtime > BURN_STALE_S:
            return None
        state = json.loads(path.read_text())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return state if isinstance(state, dict) else None


def burn_starved(reader=None):
    """The burn's plan (reader's, else burn_state's) when its cpu cap holds it
    below its need and its memory cap, else None."""
    state = (reader or burn_state)()
    if not state:
        return None
    need, mem, cpu = state.get("need"), state.get("mem"), state.get("cpu")
    if not isinstance(need, (int, float)) or not isinstance(cpu, (int, float)):
        return None
    allowed = need if not isinstance(mem, (int, float)) else min(need, mem)
    return state if cpu < allowed else None


def burn_line(state):
    """Why a gated queue starts nothing, from burn_starved's plan."""
    return (f"burn-first: the burn's cpu cap is {state['cpu']} runs, below the {state['need']} it needs; "
            "no unit starts until it has its width")
