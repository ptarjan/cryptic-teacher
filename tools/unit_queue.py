#!/usr/bin/env python3
"""Scheduled work as a queue of small units: one phase, puzzle or book each.

    python3 tools/unit_queue.py tick <queue> [--dry-run]   # start every due unit, detached; returns at once
    python3 tools/unit_queue.py plan <queue>               # what is due and why; starts nothing
    python3 tools/unit_queue.py status <queue>             # each unit's last outcome, and what runs now
    python3 tools/unit_queue.py running <queue> <key>      # exit 0 when that unit runs now (its lock is held)
    python3 tools/unit_queue.py run --timeout S [--cls C] <queue> <key> -- <argv...>   # one unit (what tick starts)
    python3 tools/unit_queue.py hand <queue> <key>         # one unit by hand, as the queue's unit(key) has it

The queues are the nightly's (tools/daily_units.py, run by
tools/daily_update.sh) and the archive.org books' (tools/book_units.py, run by
tools/acquire_books.sh). Their scheduled entry points are ticks: the scheduler
fires one every few minutes, it plans what is due and starts each due unit as
a process of its own, detached, and exits. So one slow unit holds up only
itself, and a puzzle that lands mid-morning is fetched, filed and annotated
within the next ticks rather than at the next 04:45. The same pattern as
tools/edition_queue.py's editions: fork per item, a lock per item, an
append-only ledger row per outcome, re-planned every tick.

A unit (Unit below) is a command with
  * its own lock (STATE/<queue>.locks/), so a tick never starts one twice;
  * its own time limit: past it the unit's process group is TERMed, then
    KILLed STOP_GRACE later, recorded as rc 124 and alerted;
  * its own tree: a queue with SLOTS runs each unit in one of SLOTS worktrees
    (<TREE>-1 .. <TREE>-<SLOTS>, tools/nightly_worktree.sh via CT_JOB), each
    holding only that unit's changes, so its commit is `git add -A` of its
    own tree, and a dropped unit's commits are salvaged by the next unit to
    take that tree;
  * rows in STATE/<queue>.jsonl: "start" and "end" (rc, seconds).
What is due comes from the ledger: a unit with `every` is due that long after
its last good start (one that records a day, `daily`, once per local calendar
day instead, however late the last one ran); one listed as an item (every=None) is due once, and
again ITEM_AGAIN later if it is still listed; a failure is retried after
RETRY seconds, doubling per failure in a row up to MAX_BACKOFF. `after` holds
a unit back while any unit it names is running or due (an explicit
dependency), and `trigger` makes it due when a unit it names ended well since
its own last start. `cls` caps how many of a kind run at once (the queue's
LIMITS), and SLOTS caps them all. While the batch hold exists (tools/batch_hold.py)
a tick starts no unit of the classes the queue lists in HOLD_CLS; those running
finish, and the tick says so once per hold.
A long unit (a limit over SHORT_UNIT) waits, in its own process, for the
household's memory gate (wait_for_memory) before it takes a tree or starts its
clock: its row is "wait", it counts against its class but holds no tree, and
a TERM ends it with nothing to record.
A backfill drains at the source's own pace, not a cadence: a unit that stops
with work left (its wall-clock budget spent) calls backlog_left(), its end
row says "more", and it is due again at the next tick, whatever its `every`.
"""
import argparse
import dataclasses
import hashlib
import importlib
import json
import os
import resource
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import batch_hold
import footprint
import gitio
import local_config
import mem_gate
from unit_more import backlog_left as backlog_left

TOOLS = Path(__file__).resolve().parent
QUEUES = {"daily": "daily_units", "books": "book_units"}
STATE = Path(os.environ.get("UNIT_QUEUE_STATE")
             or Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "cryptic-teacher" / "units")
RETRY = 600
MAX_BACKOFF = 6 * 3600
ITEM_AGAIN = 24 * 3600
STOP_GRACE = 60
#: A unit's exit when its tree was taken under it: not run, retried.
LEASE_BUSY = 75
#: Rows older than this are dropped when the ledger is compacted (the last
#: start and end of each unit always stay).
KEEP_DAYS = 14


@dataclasses.dataclass
class Unit:
    key: str
    argv: list
    timeout: int
    cls: str = ""
    every: int | None = None
    after: tuple = ()
    trigger: tuple = ()
    retry: int = RETRY
    why: str = ""
    #: A label kept on its start row, which a queue counts budgets by.
    tag: str = ""
    #: A small unit: seconds of CPU and little memory. It is charged its own
    #: measured memory (memory_need), waits for no CPU gate (it runs at
    #: UNIT_NICE) and not for the household's gate on long jobs.
    light: bool = False
    #: Reads nothing under puzzles/: it runs in one of the queue's TOOLS_SLOTS
    #: trees (TOOLS_TREE-1 ...), which hold tools/ alone and are ready in
    #: seconds, never in line for a whole tree.
    tools_only: bool = False
    #: False: a failure is retried every `retry`, never further apart (a
    #: refusal that is news about the account, not the unit).
    doubling: bool = True
    #: A unit that records one row a local calendar day: due once per date,
    #: not `every` seconds after its last good start, which lets one late run
    #: push the next past midnight. Its run is told the day (UNIT_DAY).
    daily: bool = False


def local_day(t):
    """The local calendar date of epoch second `t`, YYYY-MM-DD."""
    return time.strftime("%Y-%m-%d", time.localtime(t))


def log(line, out=sys.stderr):
    print(f"{time.strftime('%H:%M:%S')} {line}", file=out, flush=True)


def queue_module(name):
    """The queue's module; UNIT_QUEUE_PATH adds a folder whose <name>_units.py
    defines one (tests/test_unit_queue.sh's fake)."""
    extra = os.environ.get("UNIT_QUEUE_PATH")
    if extra:
        sys.path.insert(0, extra)
    if name not in QUEUES and not extra:
        sys.exit(f"unit_queue: no queue {name!r} (one of {', '.join(QUEUES)})")
    return importlib.import_module(QUEUES.get(name) or f"{name}_units")


def main_checkout():
    """The checkout every tree shares state with (its logs, the tree leases)."""
    return gitio.live_checkout(strict=True)


def lock_path(queue, key):
    d = STATE / f"{queue}.locks"
    d.mkdir(parents=True, exist_ok=True)
    return d / (hashlib.sha256(key.encode()).hexdigest()[:20] + ".lock")


def try_lock(path):
    """An open file holding `path`'s lock, or None when another holds it."""
    import fcntl
    f = open(path, "a")  # returned open: the lock is held while it is
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        return None
    return f


def held(path):
    if not path.exists():
        return False
    f = try_lock(path)
    if f is None:
        return True
    f.close()
    return False


class Ledger:
    def __init__(self, queue):
        self.queue = queue
        self.path = STATE / f"{queue}.jsonl"
        self.rows = []
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            text = ""
        for line in text.split("\n"):
            if line.strip():
                try:
                    self.rows.append(json.loads(line))
                except ValueError:
                    continue  # a line cut off by a kill mid-write
        self.last_start, self.last_end, self.last_ok, self.fails, self.last_wait = {}, {}, {}, {}, {}
        for r in self.rows:
            k = r["key"]
            if r["event"] == "wait":
                self.last_wait[k] = r
            elif r["event"] == "start":
                self.last_start[k] = r
            elif r["event"] == "end":
                self.last_end[k] = r
                if r.get("rc") == 0:
                    self.last_ok[k] = r
                    self.fails[k] = 0
                else:
                    self.fails[k] = self.fails.get(k, 0) + 1

    def append(self, row):
        STATE.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, (json.dumps(row) + "\n").encode())
        finally:
            os.close(fd)

    def running(self, key):
        return held(lock_path(self.queue, key))

    def running_units(self):
        """{key: its start row} of every unit that started and holds its lock now."""
        waiting = self.waiting_units()
        return {k: r for k, r in self.last_start.items()
                if k not in waiting and (k not in self.last_end or self.last_end[k]["at"] < r["at"]) and self.running(k)}

    def waiting_units(self):
        """{key: its wait row} of every unit holding its lock that waits for
        memory (wait_for_memory) and has not started."""
        return {k: r for k, r in self.last_wait.items()
                if all(seen[k]["at"] < r["at"] for seen in (self.last_start, self.last_end) if k in seen)
                and self.running(k)}

    def started_since(self, prefix, t, tag=None):
        """How many units the queue began since `t`, those still waiting for memory among them."""
        begun = [r for r in self.rows if r["event"] == "start"] + list(self.waiting_units().values())
        return sum(1 for r in begun if r["key"].startswith(prefix) and r["at"] >= t
                   and (tag is None or r.get("tag") == tag))

    def compact(self):
        """Drop rows older than KEEP_DAYS, keeping each unit's last start and
        end; whole-or-none (temp + rename). Skipped while another tick holds
        the queue's lock."""
        cut = time.time() - KEEP_DAYS * 86400
        keep = {id(r) for r in (*self.last_start.values(), *self.last_end.values())}
        rows = [r for r in self.rows if r["at"] >= cut or id(r) in keep]
        if len(rows) == len(self.rows):
            return
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        tmp.replace(self.path)


def why_due(unit, ledger, now, due_keys=()):
    """Why `unit` is due now, or None when it is not."""
    k = unit.key
    if ledger.running(k):
        return None
    for a in unit.after:
        if ledger.running(a) or a in due_keys:
            return None
    start, end, ok = ledger.last_start.get(k), ledger.last_end.get(k), ledger.last_ok.get(k)
    # A new day's row does not wait out the backoff of an earlier day's failures.
    new_day = unit.daily and start is not None and local_day(start["at"]) != local_day(now)
    if not new_day and end is not None and end.get("rc") != 0 and (ok is None or end["at"] > ok["at"]):
        wait = min(unit.retry * 2 ** max(0, ledger.fails.get(k, 1) - 1), MAX_BACKOFF) if unit.doubling else unit.retry
        if now - end["at"] < wait:
            return None
        return f"retry after rc={end.get('rc')} ({ledger.fails.get(k, 1)} in a row)"
    if start is not None and (end is None or end["at"] < start["at"]):
        # Started and never ended, and its lock is free: the run was dropped.
        if now - start["at"] < unit.retry:
            return None
        return "its last run was dropped"
    if ok is not None and ok is end and ok.get("more"):
        return "backlog left"
    for t in unit.trigger:
        tok = ledger.last_ok.get(t)
        if tok is not None and (start is None or tok["at"] > start["at"]):
            return f"{t} ended well since"
    if ok is None:
        return unit.why or "never run"
    if unit.daily:
        if local_day(ledger.last_start.get(k, ok)["at"]) == local_day(now):
            return None
        return unit.why or f"not run today (last ran {(now - ok['at']) / 3600:.1f}h ago)"
    every =ITEM_AGAIN if unit.every is None else unit.every
    if now - ledger.last_start.get(k, ok)["at"] >= every:
        return unit.why or f"last ran {(now - ok['at']) / 3600:.1f}h ago"
    return None


def due_units(mod, ledger, now=None):
    """[(unit, why)] in the queue's order, each due now, before the class
    and slot caps."""
    now = time.time() if now is None else now
    units = mod.plan(ledger, now)
    # Two passes: `after` looks at what else is due.
    first = {u.key for u in units if why_due(u, ledger, now) is not None}
    out = []
    for u in units:
        why = why_due(u, ledger, now, first - {u.key})
        if why is not None:
            out.append((u, why))
    return out


#: What a light unit is charged until it has run and been measured.
LIGHT_NEED = 300 << 20
LIGHT_MIN = 64 << 20
#: A need is the highest of this many last measured runs, and a quarter more.
NEED_RUNS = 5


def memory_need(unit, ledger):
    """Bytes `unit` is charged at its start: from its own measured peaks (the
    "peak" MB of its end rows). Only a light unit is charged under
    mem_gate.UNIT. A claude unit is charged UNIT: its growth is what
    mem_gate.FLOOR keeps free."""
    if unit.cls == "claude" and not unit.light:
        return mem_gate.UNIT
    peaks = [r["peak"] for r in ledger.rows if r["key"] == unit.key and r["event"] == "end" and r.get("peak")]
    measured = (max(peaks[-NEED_RUNS:]) << 20) * 5 // 4 if peaks else 0
    if unit.light:
        return max(LIGHT_MIN, measured) if peaks else LIGHT_NEED
    return max(mem_gate.UNIT, measured)


def spawn(queue, unit, logfile):
    """Start `unit`'s runner in a session of its own, holding none of this
    process's descriptors (the scheduler's lock, the tick's tree lease)."""
    env = {k: v for k, v in os.environ.items() if k not in ("CT_IN_WORKTREE", "CT_JOB")}
    argv = [sys.executable, str(TOOLS / "unit_queue.py"), "run", "--timeout", str(unit.timeout), "--cls", unit.cls,
            *(["--tag", unit.tag] if unit.tag else []), *(["--light"] if unit.light else []),
            *(["--tools-only"] if unit.tools_only else []), queue, unit.key, "--", *unit.argv]
    with open(logfile, "a") as out:
        subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=env,
                         cwd=str(main_checkout()), start_new_session=True, close_fds=True)


#: Headroom (bytes) kept free after starting a unit that is not claude-class.
#: The 3 GB mem_gate.FLOOR suits claude sessions, which grow; the overnight
#: burn keeps ~2.5 GB available on this 14 GB box, so under that floor every
#: fetcher, ratings, checks and blog unit waited from 2026-11-14. Their
#: measured peak RSS in .update.log is 399 MB (ratings) to 630 MB (the worst
#: blog-facts row-cache build), so 1 GB of headroom beyond the UNIT charge
#: covers the biggest light unit with room to spare and starts at ~1.6 GB.
#: This floor stands beside the household's gate (wait_for_memory), which only
#: weighs this room against what the machine has left: the floor also holds
#: when the room holds little, covers the short units, charges the units one
#: tick starts together, and is the only gate where the household tool is not.
LIGHT_FLOOR = 1 << 30
#: What the memory gate reads (tests swap it); None is mem_gate.available.
MEM_READER = None
#: What the CPU gate reads (tests swap it); None is unit_load.
LOAD_READER = None


def unit_load():
    """The CPU gate's figure: the run queue less nice-19 work
    (mem_gate.foreground_load), where /proc has it, else the load average.
    Every unit runs at UNIT_NICE, so it takes cores only from other niced
    work, never from the bridge or a shell; a gate on the whole load average
    stayed shut for days while the corpus job and the burn (both nice 19)
    held it at 3-4 per core, and the daily units it held back starved."""
    fg = mem_gate.foreground_load()
    return mem_gate.load() if fg is None else fg
#: What the burn-first gate reads (tests swap it); None is mem_gate.burn_state.
BURN_READER = None


def tick(queue, dry=False):
    began = time.monotonic()
    mod = queue_module(queue)
    STATE.mkdir(parents=True, exist_ok=True)
    tl = try_lock(STATE / f"{queue}.tick.lock")
    if tl is None:
        print(f"{queue}: another tick is planning; leaving it")
        return 0
    ledger = Ledger(queue)
    if not dry:
        ledger.compact()
    now = time.time()
    running = ledger.running_units()
    # Units waiting for memory count against their class, so no more pile up
    # behind them, but hold no tree.
    queued = ledger.waiting_units()
    per_cls = {}
    for r in (*running.values(), *queued.values()):
        per_cls[r.get("cls", "")] = per_cls.get(r.get("cls", ""), 0) + 1
    small = sum(1 for r in running.values() if r.get("tools_only"))
    free = getattr(mod, "SLOTS", 0) - (len(running) - small) if getattr(mod, "SLOTS", 0) else None
    free_small = getattr(mod, "TOOLS_SLOTS", 0) - small
    charged = 0
    started, waiting = [], []
    memory_bound = cpu_bound = burn_bound = False
    starved = mem_gate.burn_starved(BURN_READER)
    cpu_now = None
    hold_cls = getattr(mod, "HOLD_CLS", ()) if batch_hold.held() else ()
    if hold_cls and batch_hold.say_once(queue):
        print(f"{queue}: batch hold since {batch_hold.since()} ({batch_hold.path()}): no {'/'.join(hold_cls)} "
              "unit starts until it is removed; running ones finish")
    # Outside the hours small_footprint_hours gives (tools/footprint.py), what the queue says waits for them.
    waits = getattr(mod, "waits_for_hours", None) if footprint.closed(now) else None
    later = []
    for unit, why in due_units(mod, ledger, now):
        if unit.cls in hold_cls:
            continue
        if waits and waits(unit):
            later.append(unit.key)
            continue
        cap = mod.LIMITS.get(unit.cls)
        if (free_small <= 0 if unit.tools_only else free is not None and free <= 0) or (cap is not None and per_cls.get(unit.cls, 0) >= cap):
            waiting.append(unit.key)
            continue
        shared = getattr(mod, "SHARED_CAP", None)  # classes capped together
        if shared and unit.cls in shared[0] and sum(per_cls.get(c, 0) for c in shared[0]) >= shared[1]:
            waiting.append(unit.key)
            continue
        if starved:
            waiting.append(unit.key)
            if not burn_bound:
                burn_bound = True
                print(f"{queue}: {mem_gate.burn_line(starved)}; due units wait for the next tick")
            continue
        floor = mem_gate.FLOOR if unit.cls == "claude" and not unit.light else LIGHT_FLOOR
        need = memory_need(unit, ledger)
        if not mem_gate.room(charged, MEM_READER, floor=floor, unit=need):
            waiting.append(unit.key)
            if not memory_bound:
                memory_bound = True
                print(f"{queue}: memory-bound: {unit.key} needs {need >> 20} MB beside {floor >> 20} MB kept free; "
                      "it waits for the next tick")
            continue
        if cpu_now is None and not unit.light:
            cpu_now = [(LOAD_READER or unit_load)()]  # one read a tick: unit_load samples for ~1 s
        if not unit.light and not mem_gate.cpu_room(len(started), lambda: cpu_now[0]):
            waiting.append(unit.key)
            if not cpu_bound:
                cpu_bound = True
                print(f"{queue}: cpu-bound: un-niced load over {mem_gate.LOAD_PER_CORE:g} per core; due units wait for the next tick")
            continue
        print(f"{'[dry run] would start' if dry else 'start'} {unit.key} ({why})")
        if not dry:
            spawn(queue, unit, main_checkout() / mod.LOG)
        started.append(unit.key)
        charged += need
        per_cls[unit.cls] = per_cls.get(unit.cls, 0) + 1
        if unit.tools_only:
            free_small -= 1
        elif free is not None:
            free -= 1
    print(f"{queue}: {len(running)} running ({' '.join(sorted(running)) or 'none'}), "
          f"{len(started)} started, {len(waiting)} due waiting for a slot"
          + (f" ({' '.join(waiting[:8])}{' ...' if len(waiting) > 8 else ''})" if waiting else "")
          + (f", {len(later)} due waiting for this machine's hours" if later else "")
          + (f", {len(queued)} waiting for memory ({' '.join(sorted(queued))})" if queued else "")
          + f"; planned in {time.monotonic() - began:.1f}s")
    if hasattr(mod, "after_tick") and not dry:
        mod.after_tick(Ledger(queue), now)
    if not dry and getattr(mod, "SLOTS", 0) and not running and not started and not waiting:
        sweep_trees(mod)
    if not dry:
        start_idle_sweep(main_checkout() / mod.LOG)
        if footprint.on():
            trim_transcripts(main_checkout() / mod.LOG)
    return 0


def trim_transcripts(logfile):
    """Small footprint (tools/footprint.py): cut the images of finished sessions,
    detached so the tick returns at once. The pass itself holds a lock and runs at
    most every few minutes (tools/transcript_prune.py --finished)."""
    with open(logfile, "a") as out:
        subprocess.Popen([sys.executable, str(TOOLS / "transcript_prune.py"), "--finished"], stdin=subprocess.DEVNULL,
                         stdout=out, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True, preexec_fn=_niced)


def sweep_trees(mod):
    """The queue is at rest: drop its idle slot trees (tools/tree_sweep.py) if
    the disk is short of space; otherwise they are kept for the next run to reuse."""
    import tree_sweep
    try:
        tree_sweep.sweep(main_checkout(), tree_sweep.worktree_root(),
                         [f"{mod.TREE}-{n}" for n in range(1, mod.SLOTS + 1)], log=log)
    except (OSError, subprocess.SubprocessError) as e:  # a failed sweep must never fail the tick
        log(f"tree_sweep: {e}")


#: sweep_idle_trees runs at most this often, whichever queue ticks.
IDLE_SWEEP_EVERY = 3600


def start_idle_sweep(logfile):
    """sweep_idle_trees in a process of its own: it walks whole trees, and a tick only plans."""
    try:
        if time.time() - (STATE / "idle_sweep.stamp").stat().st_mtime < IDLE_SWEEP_EVERY:
            return
    except FileNotFoundError:
        pass
    with open(logfile, "a") as out:
        subprocess.Popen([sys.executable, str(TOOLS / "unit_queue.py"), "sweep"], stdin=subprocess.DEVNULL,
                         stdout=out, stderr=subprocess.STDOUT, cwd=str(main_checkout()), start_new_session=True,
                         close_fds=True, preexec_fn=_niced)


def sweep_idle_trees():
    """Drop every job tree (not only this queue's) whose job has not run for
    tree_sweep.UNUSED_DAYS, or for IDLE_HOURS while the disk is short of space
    (tree_sweep.disk_low), and the puzzle folders of the agents' and leased trees
    nobody has used for tree_sweep.SHRINK_HOURS. At most hourly."""
    import tree_sweep
    stamp = STATE / "idle_sweep.stamp"
    root = Path(tree_sweep.worktree_root())
    try:
        if not root.is_dir() or time.time() - stamp.stat().st_mtime < IDLE_SWEEP_EVERY:
            return
    except FileNotFoundError:
        pass
    try:
        stamp.touch()
        tree_sweep.sweep_idle(main_checkout(), root, log=log)
    except (OSError, subprocess.SubprocessError) as e:  # a failed sweep must never fail the tick
        log(f"tree_sweep: {e}")
    try:
        tree_sweep.shrink_idle(main_checkout(), log=log)
    except (OSError, subprocess.SubprocessError) as e:
        log(f"tree_sweep: {e}")


#: A skipped tick still runs in full this often, which is what carries a
#: pushed fix into the tick's worktree (tools/nightly_worktree.sh). For the
#: daily queue the full run is its puzzle choice (daily_update.sh pick), in a
#: process of its own: its tick plans from the last choice, every time.
FULL_EVERY = 3600


def why_run(queue, now=None):
    """Why the scheduled tick must run in full, or None when it would start
    nothing. Answered before the tick's worktree setup (~3 s of CPU: a fetch,
    a follow of the main checkout, a reset of the whole tree), so a tick with
    nothing to do costs one python start.

    Nothing can start while the host is over its memory or CPU gate: tick()
    holds every due unit back on those, whatever is due. Past the gates, a
    queue whose plan() reads only the ledger and its own files
    (SELF_PLANNING, book_units) is asked what is due, the very question the
    tick asks; one whose tick is planned by its shell (daily_update.sh picks
    the puzzles) cannot be asked here and always runs."""
    now = time.time() if now is None else now
    mod = queue_module(queue)
    stamp = STATE / f"{queue}.full_tick"
    try:
        if now - stamp.stat().st_mtime >= FULL_EVERY:
            return f"no full tick in {FULL_EVERY}s"
    except OSError:
        return "no full tick yet"
    if not mem_gate.room(0, MEM_READER) or not mem_gate.cpu_room(0, LOAD_READER or unit_load):
        return None
    if not getattr(mod, "SELF_PLANNING", False):
        return "its tick plans in the shell"
    due = due_units(mod, Ledger(queue), now)
    return f"{due[0][0].key} is due" if due else None


def idle(queue):
    """Exit status for the scheduler's shell: 0 when the tick would do
    nothing (skip it), 1 to run it, stamping that a full tick began."""
    why = why_run(queue)
    if why is None:
        return 0
    STATE.mkdir(parents=True, exist_ok=True)
    (STATE / f"{queue}.full_tick").touch()
    print(f"{queue}: tick runs: {why}", file=sys.stderr)
    return 1


def take_slot(mod, tools_only=False):
    """(fd, tree name) of the first free tree of the queue's SLOTS, its lease
    (tools/nightly_worktree.sh) held on fd 9; (None, None) when all are busy,
    or when the free ones are not made yet and the disk is under a small
    footprint's floor (tools/footprint.py). `tools_only`: of its TOOLS_SLOTS
    instead, each a few MB."""
    home = main_checkout()
    short = not tools_only and footprint.disk_short()
    base, slots = (mod.TOOLS_TREE, mod.TOOLS_SLOTS) if tools_only else (mod.TREE, mod.SLOTS)
    for n in range(1, slots + 1):
        name = f"{base}-{n}"
        if short and not (footprint.tree_root() / name).exists():
            continue
        f = try_lock(home / f".{name}.tree.lock")
        if f is not None:
            os.dup2(f.fileno(), 9, inheritable=True)
            f.close()
            return 9, name
    return None, None


def alert(text):
    """tools/alert.sh's alert(): to the room, deduplicated there.
    UNIT_QUEUE_ALERT names a command to hand the text to instead (tests)."""
    if os.environ.get("UNIT_QUEUE_ALERT"):
        subprocess.run([*os.environ["UNIT_QUEUE_ALERT"].split(), text], check=False)
        return
    subprocess.run(["bash", "-c", '. "$1/alert.sh" && alert "$2"', "alert", str(TOOLS), text], cwd=str(main_checkout()),
                   check=False)


#: The niceness every unit runs at. Units are background work, like the
#: corpus job and the OCR beside them (nice 19), and a unit's own pools size
#: themselves to the idle cores when niced (tools/parallel.py). At nice 0 the
#: hourly fetch:fetch_puzzle's reindex (six workers of 750 MB, 2026-10-15) took
#: the cores from all of them.
UNIT_NICE = mem_gate.BACKGROUND_NICE


def _niced():
    """In the unit's child before exec: down to UNIT_NICE, never back up."""
    os.nice(max(0, UNIT_NICE - os.nice(0)))


#: A unit whose limit is this or less is short and light: it starts without
#: waiting for memory.
SHORT_UNIT = 30 * 60
STOP_SIGNALS = (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)


def space_tool():
    """The household's memory gate: `job_after.py space` returns once this room
    may start another long job, letting queued ones go one at a time."""
    return Path(local_config.path("household_dir")) / "tools" / "job_after.py"


def wait_for_memory(key, tool):
    """Block until `tool space` returns. True to go on (also when it failed:
    a broken gate must not stop the queue); False when signalled to stop."""
    waiter, stopped = None, []

    def stop(sig, _):
        stopped.append(sig)
        if waiter is not None:
            waiter.terminate()
    old = {s: signal.signal(s, stop) for s in STOP_SIGNALS}
    try:
        waiter = subprocess.Popen([sys.executable, str(tool), "space"], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if stopped:
            waiter.terminate()
        for raw in waiter.stdout:
            log(f"[{key}] {raw.decode(errors='replace').rstrip()}")
        rc = waiter.wait()
    finally:
        for s, handler in old.items():
            signal.signal(s, handler)
    if stopped:
        log(f"[{key}] stopped while waiting for memory; nothing ran")
        return False
    if rc:
        log(f"[{key}] {tool.name} space failed (rc={rc}); starting anyway")
    return True


#: The longest a unit's tree may take to set up before its limit begins anyway.
SETUP_MAX = 1800
#: Seconds between looks at how much memory a running unit holds.
PEAK_EVERY = 10


def run(queue, key, timeout, cls, argv, tag="", light=False, tools_only=False, hand=False):
    """One unit in the foreground: its lock, a tree, its time limit, its rows.
    The limit counts from when its tree is ready (UNIT_READY, written by
    tools/nightly_worktree.sh): on a busy disk that alone has taken 12 minutes.
    Its output, each line prefixed with its key, goes to this process's
    stdout (the queue's log). Returns its exit status."""
    mod = queue_module(queue)
    lk = try_lock(lock_path(queue, key))
    if lk is None:
        log(f"[{key}] already running; not started twice")
        return 0
    # Before the tree and the clock: a wait costs the unit neither.
    tool = space_tool()
    if timeout > SHORT_UNIT and not light and tool.exists():
        Ledger(queue).append({"key": key, "event": "wait", "at": time.time(), "cls": cls, "pid": os.getpid(),
                              **({"tag": tag} if tag else {})})
        if not wait_for_memory(key, tool):
            return 143
        if cls in getattr(mod, "HOLD_CLS", ()) and batch_hold.held():
            log(f"[{key}] a batch hold began while it waited for memory; not started")
            return 0
    env = dict(os.environ)
    pass_fds = ()
    if getattr(mod, "SLOTS", 0):
        fd, tree = take_slot(mod, tools_only)
        if fd is None:
            log(f"[{key}] every one of the {mod.TOOLS_SLOTS if tools_only else mod.SLOTS} {mod.TOOLS_TREE if tools_only else mod.TREE} trees is busy (or unmade, the disk being short); "
                + ("NOTHING RAN: run it again when `unit_queue.py status " + queue + "` shows a tree free" if hand else "the next tick starts it"))
            # By hand, a 0 would read as the unit done.
            return LEASE_BUSY if hand else 0
        env["CT_JOB"] = tree
        if tools_only:   # tools/ alone; the main checkout is brought up to date by the jobs that need it whole
            env["CT_SPARSE"], env["CT_NO_FOLLOW"] = "tools", "1"
        # A lease nightly_worktree.sh finds taken after all is this exit, not
        # a 0 that would read as the unit done.
        env["CT_LEASE_BUSY_RC"] = str(LEASE_BUSY)
        pass_fds = (fd,)
    if light:   # its few MB are not what a wait for calm memory (nightly_worktree.sh) protects
        env["CT_PSI_MAX_SECS"] = "0"
    more = lock_path(queue, key).with_suffix(".more")
    more.unlink(missing_ok=True)
    env["UNIT_MORE"] = str(more)
    # What the unit waited for its turn at a pass over the set is no part of its limit (tools/whole_set.py).
    waits = more.with_suffix(".queued")
    waits.unlink(missing_ok=True)
    env["UNIT_QUEUED"] = os.environ["UNIT_QUEUED"] = str(waits)   # budget.queued reads it here too
    ready = more.with_suffix(".ready")
    ready.unlink(missing_ok=True)
    if pass_fds:
        env["UNIT_READY"] = str(ready)
    ledger = Ledger(queue)
    t0 = time.time()
    # The day of this start, which a daily unit records: its tree's setup may run past midnight.
    env["UNIT_DAY"] = local_day(t0)
    # The unit's soft deadline (tools/budget.py), which a unit that opts in
    # exports as CT_DEADLINE: its long passes stop there, keeping their
    # progress, rather than run into the kill below.
    import budget
    env["CT_UNIT_DEADLINE"] = str(round(t0 + budget.SHARE * timeout))
    ledger.append({"key": key, "event": "start", "at": t0, "cls": cls, "pid": os.getpid(),
                   "tree": env.get("CT_JOB"), **({"tag": tag} if tag else {}),
                   **({"tools_only": True} if tools_only else {})})
    log(f"[{key}] start{' in ' + env['CT_JOB'] if 'CT_JOB' in env else ''} (limit {timeout}s)")
    child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             env=env, pass_fds=pass_fds, start_new_session=True, preexec_fn=_niced)
    if pass_fds:
        os.close(9)  # the child holds the lease now; it is freed when the unit's last process exits
    tail = []

    def copy():
        for raw in child.stdout:
            line = raw.decode(errors="replace").rstrip("\n")
            tail.append(line)
            del tail[:-12]
            sys.stdout.write(f"[{key}] {line}\n")
            sys.stdout.flush()

    reader = threading.Thread(target=copy, daemon=True)
    reader.start()
    stopped = []

    def on_signal(sig, _):
        stopped.append(sig)
        try:
            os.killpg(child.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    for s in STOP_SIGNALS:
        signal.signal(s, on_signal)
    timed_out = False
    deadline = t0 + timeout
    peak, looked = 0, 0.0

    def setup_secs():
        """Seconds the tree's setup has taken so far, or took."""
        if not pass_fds:
            return 0
        try:
            took = ready.stat().st_mtime - t0
        except FileNotFoundError:
            took = time.time() - t0
        return min(max(0, took), SETUP_MAX)
    while True:
        if not timed_out:
            deadline = t0 + timeout + setup_secs() + budget.queued()
        if time.monotonic() - looked >= PEAK_EVERY:
            looked = time.monotonic()
            peak = max(peak, mem_gate.tree_rss([child.pid]).get(child.pid, 0))
        try:
            rc = child.wait(timeout=min(5, max(0.1, deadline - time.time())) if not stopped else STOP_GRACE)
            break
        except subprocess.TimeoutExpired:
            if stopped:
                os.killpg(child.pid, signal.SIGKILL)
                continue
            if time.time() >= deadline and not timed_out:
                timed_out = True
                log(f"[{key}] ran past its {timeout}s limit; TERM, then KILL after {STOP_GRACE}s")
                try:
                    os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                deadline = time.time() + STOP_GRACE
            elif timed_out and time.time() >= deadline:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    # Its output to the end (a `tee` the unit writes through finishes after
    # it), then what it left behind in its group goes with it.
    reader.join(timeout=10)
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    reader.join(timeout=5)
    if timed_out:
        rc = 124
    elif stopped:
        rc = 143
    secs = time.time() - t0
    # A unit gone between two looks: the largest single process of it, at least.
    peak = max(peak, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss << (0 if sys.platform == "darwin" else 10))
    setup = round(setup_secs())
    ready.unlink(missing_ok=True)
    left = more.exists()
    more.unlink(missing_ok=True)
    waits.unlink(missing_ok=True)
    last_line = next((t.strip()[:200] for t in reversed(tail) if t.strip()), "")
    ledger.append({"key": key, "event": "end", "at": time.time(), "rc": rc, "secs": round(secs),
                   "peak": peak >> 20, **({"setup": setup} if pass_fds else {}),
                   **({"more": True} if left else {}), **({"err": last_line} if rc and last_line else {})})
    log(f"[{key}] end: rc={rc} in {secs:.0f}s, peak {peak >> 20} MB{f', {setup}s of it tree setup' if pass_fds else ''}{', backlog left' if left else ''}")
    if timed_out:
        last = "\n".join(t[:200] for t in tail[-6:])
        alert(f"the {queue} unit `{key}` ran past its {timeout // 60}m limit and was killed; it is retried later and "
              f"nothing else waited on it. Its last lines:\n```\n{last}\n```")
    return rc


def hand(queue, key):
    """One unit somebody starts himself, run as a tick's is: its lock, a slot tree, its limit and its rows.
    For a queue whose module has unit(key)."""
    unit = queue_module(queue).unit(key)
    return run(queue, key, unit.timeout, unit.cls, unit.argv, hand=True)


def status(queue):
    ledger = Ledger(queue)
    running, queued = ledger.running_units(), ledger.waiting_units()
    now = time.time()
    for k in sorted(set(ledger.last_start) | set(ledger.last_end) | set(queued)):
        e, s = ledger.last_end.get(k), ledger.last_start.get(k)
        if k in queued:
            state = f"waiting for memory {(now - queued[k]['at']) / 60:.0f}m"
        elif k in running:
            state = f"running {(now - s['at']) / 60:.0f}m{' in ' + s['tree'] if s.get('tree') else ''}"
        elif e:
            state = f"rc={e.get('rc')} {(now - e['at']) / 3600:.1f}h ago in {e.get('secs', 0)}s"
        else:
            state = "dropped"
        print(f"  {k:40s} {state}{'  (' + str(ledger.fails[k]) + ' failures in a row)' if ledger.fails.get(k) else ''}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("tick", "plan", "status"):
        p = sub.add_parser(name)
        p.add_argument("queue")
    sub.choices["tick"].add_argument("--dry-run", action="store_true")
    sub.add_parser("idle").add_argument("queue")
    sub.add_parser("sweep")
    w = sub.add_parser("running")  # exit 0 when the unit's lock is held now
    w.add_argument("queue")
    w.add_argument("key")
    h = sub.add_parser("hand")
    h.add_argument("queue")
    h.add_argument("key")
    r = sub.add_parser("run")
    r.add_argument("queue")
    r.add_argument("key")
    r.add_argument("--timeout", type=int, required=True)
    r.add_argument("--cls", default="")
    r.add_argument("--tag", default="")
    r.add_argument("--light", action="store_true")
    r.add_argument("--tools-only", action="store_true")
    r.add_argument("argv", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    if args.cmd == "tick":
        return tick(args.queue, args.dry_run)
    if args.cmd == "idle":
        return idle(args.queue)
    if args.cmd == "sweep":
        sweep_idle_trees()
        return 0
    if args.cmd == "running":
        return 0 if Ledger(args.queue).running(args.key) else 1
    if args.cmd == "hand":
        return hand(args.queue, args.key)
    if args.cmd == "plan":
        mod = queue_module(args.queue)
        for unit, why in due_units(mod, Ledger(args.queue)):
            print(f"  {unit.key:40s} {why}")
        return 0
    if args.cmd == "status":
        status(args.queue)
        return 0
    argv = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
    return run(args.queue, args.key, args.timeout, args.cls, argv, args.tag, args.light, args.tools_only)


if __name__ == "__main__":
    sys.exit(main())
